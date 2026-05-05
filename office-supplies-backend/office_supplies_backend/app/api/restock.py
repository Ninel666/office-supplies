"""
Restock Request API
Warehouse creates restock requests -> admin approves -> purchaser converts to procurement plan.
"""
import uuid
from datetime import datetime

from flask import request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app import db
from app.api import restock_bp
from app.api.notification import send_notification_to_role
from app.models import (
    RestockRequest, RestockRequestItem,
    Supply, SupplyQuote, ProcurementPlan, ProcurementPlanItem, User
)
from app.utils.decorators import warehouse_required, admin_required, purchaser_required
from app.utils.roles import role_str
from app.utils.audit import audit_log

def _gen_request_no():
    date_str = datetime.now().strftime('%Y%m%d')
    random_str = uuid.uuid4().hex[:4].upper()
    return f'RR{date_str}{random_str}'


def _safe_int(v, default=None):
    if v is None:
        return default
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


@restock_bp.route('/requests', methods=['POST'])
@jwt_required()
@warehouse_required
def create_restock_request():
    """
    Body:
    {
      "remarks": "Optional",
      "items": [{"supply_id": 1, "quantity": 50, "reason": "low stock"}]
    }
    """
    uid = int(get_jwt_identity())
    data = request.get_json() or {}
    items = data.get('items') or []
    if not items:
        return jsonify({'code': 400, 'message': 'items is required'}), 400

    try:
        rr = RestockRequest(
            request_no=_gen_request_no(),
            requester_id=uid,
            status='submitted',
            remarks=data.get('remarks'),
        )
        db.session.add(rr)
        db.session.flush()

        for it in items:
            sid = _safe_int(it.get('supply_id'))
            qty = _safe_int(it.get('quantity'))
            if not sid or not qty or qty <= 0:
                db.session.rollback()
                return jsonify({'code': 400, 'message': 'Each item needs supply_id and positive quantity'}), 400
            supply = Supply.query.get(sid)
            if not supply:
                db.session.rollback()
                return jsonify({'code': 400, 'message': f'Supply {sid} not found'}), 400

            suggested = None
            try:
                if supply.max_stock_level is not None:
                    suggested = max(0, int(supply.max_stock_level) - int(supply.stock_quantity or 0))
            except Exception:
                suggested = None

            db.session.add(RestockRequestItem(
                request_id=rr.id,
                supply_id=sid,
                suggested_quantity=suggested,
                quantity=qty,
                reason=(it.get('reason') or '').strip() or None,
            ))

        db.session.commit()

        send_notification_to_role(
            'admin',
            title='Restock request awaiting approval',
            content=f'[{rr.request_no}] submitted by warehouse. Please review.',
            ntype='approval',
            related_id=rr.id,
        )
        send_notification_to_role(
            'super_admin',
            title='Restock request awaiting approval',
            content=f'[{rr.request_no}] submitted by warehouse. Please review.',
            ntype='approval',
            related_id=rr.id,
        )

        audit_log('restock.submitted', 'restock_request', rr.id, {'request_no': rr.request_no, 'items_count': len(items)})
        return jsonify({'code': 200, 'message': 'Submitted', 'data': rr.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500


@restock_bp.route('/requests', methods=['GET'])
@jwt_required()
def list_restock_requests():
    """
    Query:
      status=submitted|approved|rejected|converted
      scope=my|all  (warehouse only; default my)
      pending_approval=true (admin/super_admin)
      approved_queue=true (purchaser)
    """
    uid = int(get_jwt_identity())
    user = User.query.get(uid)
    if not user:
        return jsonify({'code': 401, 'message': 'User not found'}), 401
    r = role_str(user.role)

    status = (request.args.get('status') or '').strip() or None
    scope = (request.args.get('scope') or '').strip().lower() or None
    pending_approval = str(request.args.get('pending_approval') or '').lower() in ('true', '1', 'yes', 'on')
    approved_queue = str(request.args.get('approved_queue') or '').lower() in ('true', '1', 'yes', 'on')

    q = RestockRequest.query

    if r == 'warehouse':
        if scope != 'all':
            q = q.filter(RestockRequest.requester_id == uid)

    if pending_approval and r in ('admin', 'super_admin'):
        q = q.filter(RestockRequest.status == 'submitted')

    if approved_queue and r in ('purchaser', 'admin', 'super_admin'):
        q = q.filter(RestockRequest.status == 'approved')

    if status:
        q = q.filter(RestockRequest.status == status)

    rows = q.order_by(RestockRequest.created_at.desc()).limit(200).all()
    return jsonify({'code': 200, 'message': 'Success', 'data': [x.to_dict() for x in rows]})


@restock_bp.route('/requests/<int:req_id>', methods=['GET'])
@jwt_required()
def get_restock_request(req_id):
    rr = RestockRequest.query.get(req_id)
    if not rr:
        return jsonify({'code': 404, 'message': 'Not found'}), 404
    return jsonify({'code': 200, 'message': 'Success', 'data': rr.to_dict()})


@restock_bp.route('/requests/<int:req_id>/approve', methods=['POST'])
@jwt_required()
@admin_required
def approve_restock_request(req_id):
    uid = int(get_jwt_identity())
    rr = RestockRequest.query.get(req_id)
    if not rr:
        return jsonify({'code': 404, 'message': 'Not found'}), 404
    if rr.status != 'submitted':
        return jsonify({'code': 400, 'message': 'Request is not pending approval'}), 400

    data = request.get_json() or {}
    rr.status = 'approved'
    rr.approved_by_id = uid
    rr.approved_at = datetime.utcnow()
    rr.admin_comment = (data.get('comment') or '').strip() or None
    db.session.commit()
    audit_log('restock.approved', 'restock_request', rr.id, {'request_no': rr.request_no})

    send_notification_to_role(
        'purchaser',
        title='Approved restock request',
        content=f'[{rr.request_no}] approved. Please convert to a procurement plan and place an order.',
        ntype='procurement',
        related_id=rr.id,
    )
    return jsonify({'code': 200, 'message': 'Approved', 'data': rr.to_dict()})


@restock_bp.route('/requests/<int:req_id>/reject', methods=['POST'])
@jwt_required()
@admin_required
def reject_restock_request(req_id):
    uid = int(get_jwt_identity())
    rr = RestockRequest.query.get(req_id)
    if not rr:
        return jsonify({'code': 404, 'message': 'Not found'}), 404
    if rr.status != 'submitted':
        return jsonify({'code': 400, 'message': 'Request is not pending approval'}), 400
    data = request.get_json() or {}
    comment = (data.get('comment') or '').strip()
    if not comment:
        return jsonify({'code': 400, 'message': 'comment is required'}), 400

    rr.status = 'rejected'
    rr.rejected_by_id = uid
    rr.rejected_at = datetime.utcnow()
    rr.admin_comment = comment
    db.session.commit()
    audit_log('restock.rejected', 'restock_request', rr.id, {'request_no': rr.request_no, 'comment': comment})
    return jsonify({'code': 200, 'message': 'Rejected', 'data': rr.to_dict()})


@restock_bp.route('/requests/<int:req_id>/to-plan', methods=['POST'])
@jwt_required()
@purchaser_required
def convert_to_plan(req_id):
    """
    Convert an approved restock request into a draft procurement plan.
    Body: { "title": "...", "supplier_id": 1 (optional), "expected_delivery": "YYYY-MM-DD" (optional), "remarks": "..." }
    """
    uid = int(get_jwt_identity())
    rr = RestockRequest.query.get(req_id)
    if not rr:
        return jsonify({'code': 404, 'message': 'Not found'}), 404
    if rr.status != 'approved':
        return jsonify({'code': 400, 'message': 'Only approved requests can be converted'}), 400
    if rr.procurement_plan_id:
        return jsonify({'code': 400, 'message': 'Already converted'}), 400

    data = request.get_json() or {}
    title = (data.get('title') or '').strip()
    if not title:
        return jsonify({'code': 400, 'message': 'title is required'}), 400

    expected_delivery = None
    if data.get('expected_delivery'):
        try:
            expected_delivery = datetime.strptime(data['expected_delivery'], '%Y-%m-%d').date()
        except Exception:
            return jsonify({'code': 400, 'message': 'expected_delivery must be YYYY-MM-DD'}), 400

    supplier_id = _safe_int(data.get('supplier_id'))
    remarks = (data.get('remarks') or '').strip() or None

    def _gen_plan_no():
        date_str = datetime.now().strftime('%Y%m%d')
        random_str = uuid.uuid4().hex[:4].upper()
        return f'PP{date_str}{random_str}'

    try:
        plan = ProcurementPlan(
            plan_no=_gen_plan_no(),
            purchaser_id=uid,
            supplier_id=supplier_id,
            title=title,
            expected_delivery=expected_delivery,
            remarks=remarks or f'Converted from restock request {rr.request_no}',
            status='draft',
        )
        db.session.add(plan)
        db.session.flush()

        total = 0.0
        for it in rr.items:
            supply = Supply.query.get(it.supply_id)
            if not supply:
                continue

            unit_price = float(supply.unit_price or 0)
            if supplier_id:
                quote = SupplyQuote.query.filter_by(
                    supply_id=supply.id, supplier_id=supplier_id, is_active=True
                ).first()
                if quote:
                    unit_price = float(quote.unit_price)
            else:
                cheapest = SupplyQuote.query.filter_by(
                    supply_id=supply.id, is_active=True
                ).order_by(SupplyQuote.unit_price.asc()).first()
                if cheapest:
                    unit_price = float(cheapest.unit_price)

            qty = int(it.quantity)
            subtotal = qty * unit_price
            db.session.add(ProcurementPlanItem(
                plan_id=plan.id,
                supply_id=supply.id,
                quantity=qty,
                unit_price=unit_price,
                subtotal=subtotal,
                remarks=f'From {rr.request_no}' if not it.reason else f'{it.reason} (from {rr.request_no})',
            ))
            total += subtotal

        plan.total_amount = total
        rr.procurement_plan_id = plan.id
        rr.status = 'converted'
        db.session.commit()

        send_notification_to_role(
            'warehouse',
            title='Restock request converted to plan',
            content=f'[{rr.request_no}] converted to procurement plan [{plan.plan_no}]. Await ordering and arrival.',
            ntype='procurement',
            related_id=plan.id,
        )

        return jsonify({'code': 200, 'message': 'Converted', 'data': {'request': rr.to_dict(), 'plan': plan.to_dict()}})
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500

