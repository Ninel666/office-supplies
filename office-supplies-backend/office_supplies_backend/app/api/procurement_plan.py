"""
Procurement Plan API (purchaser role)
Flow: draft -> ordered -> partial / completed
"""
import uuid
from datetime import datetime
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models import ProcurementPlan, ProcurementPlanItem, Supply
from app.utils.decorators import purchaser_required, warehouse_required
from app.api.notification import send_notification, send_notification_to_role

plan_bp = Blueprint('plan', __name__)


def apply_plan_line_arrivals(plan: ProcurementPlan, operator_id: int, received_items: list) -> tuple:
    """
    Apply cumulative received totals per plan line and stock-in the positive delta.
    received_items: [{ "item_id": int, "received_quantity": int }, ...]
    received_quantity is the new cumulative received count for that line (not increment-only).
    """
    from app.api.inventory import add_stock_with_lock

    if not received_items:
        return True, None

    for ri in received_items:
        item_id = ri.get('item_id')
        if item_id is None:
            return False, 'Each received_items entry needs item_id'
        plan_item = ProcurementPlanItem.query.get(item_id)
        if not plan_item or plan_item.plan_id != plan.id:
            return False, f'Invalid plan item_id {item_id}'
        try:
            new_total = int(ri['received_quantity'])
        except (KeyError, TypeError, ValueError):
            return False, 'received_quantity (integer) required for each line'
        if new_total < 0:
            return False, 'received_quantity cannot be negative'
        ordered = int(plan_item.quantity)
        prev = int(plan_item.received_quantity or 0)
        capped = min(new_total, ordered)
        if capped < prev:
            return False, (
                f'Cannot reduce received quantity for plan line {item_id} '
                f'(recorded {prev}, requested cumulative {new_total})'
            )
        delta = capped - prev
        if delta > 0:
            ok, msg = add_stock_with_lock(
                supply_id=plan_item.supply_id,
                quantity=delta,
                operator_id=operator_id,
                reference_type='procurement_plan',
                reference_id=plan.id,
                remarks=f'Stock-in from plan {plan.plan_no}',
            )
            if not ok:
                return False, msg
        plan_item.received_quantity = capped

    return True, None


def generate_plan_no():
    date_str = datetime.now().strftime('%Y%m%d')
    random_str = uuid.uuid4().hex[:4].upper()
    return f'PP{date_str}{random_str}'


@plan_bp.route('', methods=['GET'])
@jwt_required()
@purchaser_required
def get_plans():
    """Get procurement plan list for the current purchaser"""
    current_user_id = get_jwt_identity()
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status')

    query = ProcurementPlan.query.filter_by(purchaser_id=current_user_id)
    if status:
        query = query.filter_by(status=status)

    pagination = query.order_by(ProcurementPlan.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return jsonify({
        'code': 200, 'message': 'Success',
        'data': {
            'list': [p.to_dict() for p in pagination.items],
            'total': pagination.total,
            'page': page,
            'pages': pagination.pages
        }
    })


@plan_bp.route('', methods=['POST'])
@jwt_required()
@purchaser_required
def create_plan():
    """
    Create a new procurement plan.
    Body example:
    {
        "title": "Q1 Office Supplies",
        "supplier_id": 1,
        "expected_delivery": "2024-02-01",
        "items": [{"supply_id": 1, "quantity": 100, "unit_price": 5.5}]
    }
    """
    current_user_id = get_jwt_identity()
    data = request.get_json()

    if not data.get('title') or not data.get('items'):
        return jsonify({'code': 400, 'message': 'title and items are required'}), 400

    try:
        plan = ProcurementPlan(
            plan_no=generate_plan_no(),
            purchaser_id=current_user_id,
            supplier_id=data.get('supplier_id'),
            title=data['title'],
            expected_delivery=datetime.strptime(data['expected_delivery'], '%Y-%m-%d').date()
                if data.get('expected_delivery') else None,
            remarks=data.get('remarks'),
            status='draft'
        )
        db.session.add(plan)
        db.session.flush()

        total = 0
        for item_data in data['items']:
            supply = Supply.query.get(item_data['supply_id'])
            if not supply:
                db.session.rollback()
                return jsonify({'code': 400, 'message': f'Supply {item_data["supply_id"]} not found'}), 400

            subtotal = item_data['quantity'] * float(item_data['unit_price'])
            item = ProcurementPlanItem(
                plan_id=plan.id,
                supply_id=supply.id,
                quantity=item_data['quantity'],
                unit_price=item_data['unit_price'],
                subtotal=subtotal,
                remarks=item_data.get('remarks')
            )
            db.session.add(item)
            total += subtotal

        plan.total_amount = total
        db.session.commit()
        return jsonify({'code': 200, 'message': 'Plan created', 'data': plan.to_dict()})

    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500


@plan_bp.route('/<int:plan_id>', methods=['GET'])
@jwt_required()
@purchaser_required
def get_plan(plan_id):
    """Get procurement plan detail"""
    plan = ProcurementPlan.query.get(plan_id)
    if not plan:
        return jsonify({'code': 404, 'message': 'Plan not found'}), 404
    return jsonify({'code': 200, 'message': 'Success', 'data': plan.to_dict()})


@plan_bp.route('/<int:plan_id>/status', methods=['PUT'])
@jwt_required()
@purchaser_required
def update_plan_status(plan_id):
    """
    Update procurement plan status.
    - draft -> ordered
    - ordered -> partial / completed
    When goods arrive (partial/completed), pass received_items to trigger
    automatic stock-in for each line item.

    Body example (on arrival):
    {
        "status": "completed",
        "received_items": [{"item_id": 1, "received_quantity": 100}]
    }
    """
    current_user_id = get_jwt_identity()
    plan = ProcurementPlan.query.get(plan_id)
    if not plan:
        return jsonify({'code': 404, 'message': 'Plan not found'}), 404

    data = request.get_json()
    new_status = data.get('status')

    valid_transitions = {
        'draft': ['ordered', 'cancelled'],
        'ordered': ['partial', 'completed', 'cancelled'],
        'partial': ['completed', 'cancelled']
    }

    if new_status not in valid_transitions.get(plan.status, []):
        return jsonify({'code': 400, 'message': f'Cannot transition from {plan.status} to {new_status}'}), 400

    try:
        plan.status = new_status

        if new_status in ['partial', 'completed']:
            received_items = data.get('received_items', [])
            plan.actual_delivery = datetime.utcnow().date()

            ok_arrival, err_arrival = apply_plan_line_arrivals(
                plan, int(current_user_id), received_items
            )
            if not ok_arrival:
                db.session.rollback()
                return jsonify({'code': 400, 'message': err_arrival}), 400

            send_notification_to_role(
                'warehouse',
                title='Procurement Plan Arrived',
                content=f'Plan [{plan.plan_no}] has arrived. Please verify stock.',
                ntype='procurement',
                related_id=plan_id
            )

        db.session.commit()
        return jsonify({'code': 200, 'message': 'Status updated', 'data': plan.to_dict()})

    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500


@plan_bp.route('/<int:plan_id>/record-arrival', methods=['POST'])
@jwt_required()
@warehouse_required
def warehouse_record_plan_arrival(plan_id):
    """
    Warehouse records goods arrival against an ordered / partial plan (stock-in + line totals).
    Body: { "received_items": [{ "item_id": 1, "received_quantity": 50 }, ...] }
    Plan status moves ordered→partial when any line has receipt, and to completed when all lines are fully received.
    """
    plan = ProcurementPlan.query.get(plan_id)
    if not plan:
        return jsonify({'code': 404, 'message': 'Plan not found'}), 404
    if plan.status not in ('ordered', 'partial'):
        return jsonify({
            'code': 400,
            'message': 'Only ordered or partial plans can record arrival this way',
        }), 400

    data = request.get_json() or {}
    received_items = data.get('received_items', [])
    if not received_items:
        return jsonify({'code': 400, 'message': 'received_items is required'}), 400

    uid = int(get_jwt_identity())
    try:
        ok_arrival, err_arrival = apply_plan_line_arrivals(plan, uid, received_items)
        if not ok_arrival:
            db.session.rollback()
            return jsonify({'code': 400, 'message': err_arrival}), 400

        items = plan.items
        any_recv = any(int(i.received_quantity or 0) > 0 for i in items)
        all_done = items and all(
            int(i.received_quantity or 0) >= int(i.quantity) for i in items
        )
        if plan.status == 'ordered' and any_recv:
            plan.status = 'partial'
        if all_done:
            plan.status = 'completed'
        if not plan.actual_delivery:
            plan.actual_delivery = datetime.utcnow().date()

        db.session.commit()

        send_notification_to_role(
            'purchaser',
            title='Plan arrival recorded',
            content=f'Warehouse recorded receipt for plan [{plan.plan_no}].',
            ntype='procurement',
            related_id=plan_id,
        )
        return jsonify({'code': 200, 'message': 'Arrival recorded', 'data': plan.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500