"""
Purchase Order API
Flow: purchaser submits PO -> uploads payment proof -> supplier confirms payment -> supplier ships -> warehouse stocks in.
"""
import uuid
from datetime import datetime

from flask import request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app import db
from app.api import purchase_bp
from app.api.notification import send_notification_to_role, send_notification
from app.models import (
    PurchaseOrder, PurchaseOrderItem,
    ProcurementPlan, ProcurementPlanItem,
    Supply, SupplyQuote, Supplier, User
)
from app.utils.decorators import purchaser_required, roles_required, warehouse_required
from app.utils.roles import role_str
from app.utils.audit import audit_log


def _gen_po_no():
    date_str = datetime.now().strftime('%Y%m%d')
    random_str = uuid.uuid4().hex[:4].upper()
    return f'PO{date_str}{random_str}'


def _safe_int(v, default=None):
    if v is None:
        return default
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _require_supplier_user() -> tuple:
    uid = int(get_jwt_identity())
    user = User.query.get(uid)
    if not user:
        return None, (jsonify({'code': 401, 'message': 'User not found'}), 401)
    if role_str(user.role) != 'supplier':
        return None, (jsonify({'code': 403, 'message': 'Supplier permission required'}), 403)
    if not user.supplier_id:
        return None, (jsonify({'code': 400, 'message': 'Supplier account is not linked to a supplier company'}), 400)
    return user, None


# ==================== Purchaser ====================

@purchase_bp.route('/orders', methods=['GET'])
@jwt_required()
@purchaser_required
def purchaser_list_orders():
    """List purchase orders created by current purchaser."""
    uid = int(get_jwt_identity())
    status = (request.args.get('status') or '').strip() or None
    q = PurchaseOrder.query.filter(PurchaseOrder.created_by_id == uid)
    if status:
        q = q.filter(PurchaseOrder.status == status)
    rows = q.order_by(PurchaseOrder.created_at.desc()).limit(200).all()
    return jsonify({'code': 200, 'message': 'Success', 'data': [o.to_dict() for o in rows]})


@purchase_bp.route('/orders/<int:order_id>', methods=['GET'])
@jwt_required()
@purchaser_required
def purchaser_get_order(order_id):
    uid = int(get_jwt_identity())
    o = PurchaseOrder.query.get(order_id)
    if not o:
        return jsonify({'code': 404, 'message': 'Order not found'}), 404
    if int(o.created_by_id) != uid:
        return jsonify({'code': 403, 'message': 'Can only view your own orders'}), 403
    return jsonify({'code': 200, 'message': 'Success', 'data': o.to_dict()})


@purchase_bp.route('/orders/from-plan/<int:plan_id>', methods=['POST'])
@jwt_required()
@purchaser_required
def create_order_from_plan(plan_id):
    """
    Create a purchase order from a procurement plan.
    Body: { supplier_id: int }
    """
    uid = int(get_jwt_identity())
    plan = ProcurementPlan.query.get(plan_id)
    if not plan:
        return jsonify({'code': 404, 'message': 'Plan not found'}), 404
    if int(plan.purchaser_id) != uid:
        return jsonify({'code': 403, 'message': 'Can only create orders from your own plans'}), 403

    data = request.get_json() or {}
    supplier_id = _safe_int(data.get('supplier_id'))
    if not supplier_id:
        return jsonify({'code': 400, 'message': 'supplier_id is required'}), 400
    sup = Supplier.query.get(supplier_id)
    if not sup or not sup.is_active:
        return jsonify({'code': 400, 'message': 'Invalid supplier_id'}), 400
    if not plan.items:
        return jsonify({'code': 400, 'message': 'Plan has no items'}), 400

    # Only allow one active PO per plan+supplier in demo flow (avoid confusion).
    existing = PurchaseOrder.query.filter_by(plan_id=plan.id, supplier_id=supplier_id).order_by(
        PurchaseOrder.created_at.desc()
    ).first()
    if existing and existing.status != 'cancelled':
        return jsonify({'code': 400, 'message': 'An order for this plan and supplier already exists'}), 400

    try:
        o = PurchaseOrder(
            order_no=_gen_po_no(),
            plan_id=plan.id,
            supplier_id=supplier_id,
            status='submitted',
            created_by_id=uid,
        )
        db.session.add(o)
        db.session.flush()

        total = 0.0
        for pi in plan.items:
            supply = Supply.query.get(pi.supply_id)
            if not supply:
                continue
            unit_price = float(pi.unit_price)
            # If plan didn't pin a supplier quote price, fall back to supplier quote for PO.
            quote = SupplyQuote.query.filter_by(
                supply_id=supply.id, supplier_id=supplier_id, is_active=True
            ).first()
            if quote:
                unit_price = float(quote.unit_price)
            qty = int(pi.quantity)
            subtotal = qty * unit_price
            total += subtotal
            db.session.add(PurchaseOrderItem(
                order_id=o.id,
                plan_item_id=pi.id,
                supply_id=supply.id,
                quantity=qty,
                unit_price=unit_price,
                subtotal=subtotal,
                remarks=pi.remarks,
            ))

        # Also set plan supplier_id for visibility (optional).
        plan.supplier_id = supplier_id
        plan.total_amount = total

        db.session.commit()

        # Notify supplier role (by company) via in-app notifications.
        send_notification_to_role(
            'supplier',
            title='New purchase order',
            content=f'Order [{o.order_no}] has been submitted. Awaiting payment proof.',
            ntype='procurement',
            related_id=o.id,
        )

        audit_log('po.created', 'purchase_order', o.id, {'order_no': o.order_no, 'plan_id': o.plan_id, 'supplier_id': o.supplier_id})
        return jsonify({'code': 200, 'message': 'Order submitted', 'data': o.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500


@purchase_bp.route('/orders/<int:order_id>/upload-pay-proof', methods=['POST'])
@jwt_required()
@purchaser_required
def upload_pay_proof(order_id):
    uid = int(get_jwt_identity())
    o = PurchaseOrder.query.get(order_id)
    if not o:
        return jsonify({'code': 404, 'message': 'Order not found'}), 404
    if int(o.created_by_id) != uid:
        return jsonify({'code': 403, 'message': 'Can only update your own orders'}), 403
    if o.status not in ('submitted', 'pay_proof_uploaded'):
        return jsonify({'code': 400, 'message': 'Cannot upload payment proof in current status'}), 400

    data = request.get_json() or {}
    url = (data.get('pay_proof_url') or '').strip()
    if not url:
        return jsonify({'code': 400, 'message': 'pay_proof_url is required'}), 400
    o.pay_proof_url = url
    o.pay_comment = (data.get('comment') or '').strip() or None
    o.status = 'pay_proof_uploaded'
    db.session.commit()
    audit_log('po.pay_proof_uploaded', 'purchase_order', o.id, {'order_no': o.order_no})

    send_notification_to_role(
        'supplier',
        title='Payment proof uploaded',
        content=f'[{o.order_no}] purchaser uploaded payment proof. Please confirm payment.',
        ntype='procurement',
        related_id=o.id,
    )
    return jsonify({'code': 200, 'message': 'Uploaded', 'data': o.to_dict()})


# ==================== Supplier ====================

@purchase_bp.route('/supplier/orders', methods=['GET'])
@jwt_required()
@roles_required('supplier')
def supplier_list_orders():
    user, err = _require_supplier_user()
    if err:
        return err
    q = PurchaseOrder.query.filter(PurchaseOrder.supplier_id == int(user.supplier_id))
    rows = q.order_by(PurchaseOrder.created_at.desc()).limit(200).all()
    return jsonify({'code': 200, 'message': 'Success', 'data': [o.to_dict() for o in rows]})


@purchase_bp.route('/supplier/orders/<int:order_id>/confirm-payment', methods=['POST'])
@jwt_required()
@roles_required('supplier')
def supplier_confirm_payment(order_id):
    user, err = _require_supplier_user()
    if err:
        return err
    o = PurchaseOrder.query.get(order_id)
    if not o:
        return jsonify({'code': 404, 'message': 'Order not found'}), 404
    if int(o.supplier_id) != int(user.supplier_id):
        return jsonify({'code': 403, 'message': 'Not your supplier order'}), 403
    if o.status != 'pay_proof_uploaded':
        return jsonify({'code': 400, 'message': 'Order is not awaiting payment confirmation'}), 400

    o.status = 'payment_confirmed'
    o.payment_confirmed_by_id = int(user.id)
    o.payment_confirmed_at = datetime.utcnow()
    db.session.commit()
    audit_log('po.payment_confirmed', 'purchase_order', o.id, {'order_no': o.order_no})

    send_notification(
        user_id=int(o.created_by_id),
        title='Payment confirmed',
        content=f'Supplier confirmed payment for order [{o.order_no}]. Please wait for shipment.',
        ntype='procurement',
        related_id=o.id,
    )
    return jsonify({'code': 200, 'message': 'Confirmed', 'data': o.to_dict()})


@purchase_bp.route('/supplier/orders/<int:order_id>/ship', methods=['POST'])
@jwt_required()
@roles_required('supplier')
def supplier_ship(order_id):
    user, err = _require_supplier_user()
    if err:
        return err
    o = PurchaseOrder.query.get(order_id)
    if not o:
        return jsonify({'code': 404, 'message': 'Order not found'}), 404
    if int(o.supplier_id) != int(user.supplier_id):
        return jsonify({'code': 403, 'message': 'Not your supplier order'}), 403
    if o.status != 'payment_confirmed':
        return jsonify({'code': 400, 'message': 'Order is not ready to ship'}), 400

    data = request.get_json() or {}
    tn = (data.get('tracking_no') or '').strip()
    if len(tn) < 2:
        return jsonify({'code': 400, 'message': 'tracking_no is required'}), 400
    o.tracking_no = tn
    o.carrier_name = (data.get('carrier_name') or '').strip() or None
    o.status = 'shipped'
    o.shipped_by_id = int(user.id)
    o.shipped_at = datetime.utcnow()
    db.session.commit()
    audit_log('po.shipped', 'purchase_order', o.id, {'order_no': o.order_no, 'tracking_no': tn, 'carrier_name': o.carrier_name})

    send_notification_to_role(
        'warehouse',
        title='Inbound shipment',
        content=f'Order [{o.order_no}] shipped (tracking: {tn}). Please receive and stock in on arrival.',
        ntype='procurement',
        related_id=o.id,
    )
    return jsonify({'code': 200, 'message': 'Shipped', 'data': o.to_dict()})


# ==================== Warehouse ====================

@purchase_bp.route('/warehouse/inbound-orders', methods=['GET'])
@jwt_required()
@warehouse_required
def warehouse_inbound_orders():
    rows = PurchaseOrder.query.filter(PurchaseOrder.status == 'shipped').order_by(
        PurchaseOrder.shipped_at.desc()
    ).limit(200).all()
    return jsonify({'code': 200, 'message': 'Success', 'data': [o.to_dict() for o in rows]})


@purchase_bp.route('/warehouse/orders', methods=['GET'])
@jwt_required()
@warehouse_required
def warehouse_list_orders():
    """
    Warehouse portal: list orders by status.
    Query: ?status=shipped|stocked_in|received|...
    Default: shipped.
    """
    status = (request.args.get('status') or 'shipped').strip() or 'shipped'
    q = PurchaseOrder.query.filter(PurchaseOrder.status == status)
    if status == 'shipped':
        q = q.order_by(PurchaseOrder.shipped_at.desc())
    elif status == 'stocked_in':
        q = q.order_by(PurchaseOrder.stocked_in_at.desc())
    else:
        q = q.order_by(PurchaseOrder.updated_at.desc())
    rows = q.limit(200).all()
    return jsonify({'code': 200, 'message': 'Success', 'data': [o.to_dict() for o in rows]})


@purchase_bp.route('/warehouse/orders/<int:order_id>/receive-and-stock-in', methods=['POST'])
@jwt_required()
@warehouse_required
def warehouse_receive_and_stock_in(order_id):
    """
    Demo: receive full quantities and stock-in.
    Optionally body: { received_items: [{ item_id, received_quantity }, ...] } with cumulative counts.
    """
    from app.api.inventory import add_stock_with_lock

    uid = int(get_jwt_identity())
    o = PurchaseOrder.query.get(order_id)
    if not o:
        return jsonify({'code': 404, 'message': 'Order not found'}), 404
    if o.status != 'shipped':
        return jsonify({'code': 400, 'message': 'Only shipped orders can be received'}), 400

    data = request.get_json() or {}
    received_items = data.get('received_items')

    # Build received quantities map (cumulative)
    recv_map = {}
    if received_items:
        for ri in received_items:
            iid = _safe_int(ri.get('item_id'))
            rq = _safe_int(ri.get('received_quantity'))
            if not iid or rq is None or rq < 0:
                return jsonify({'code': 400, 'message': 'Invalid received_items'}), 400
            recv_map[iid] = rq

    try:
        for it in o.items:
            ordered = int(it.quantity)
            new_total = recv_map.get(it.id, ordered)
            new_total = min(max(int(new_total), 0), ordered)
            prev = int(it.received_quantity or 0)
            if new_total < prev:
                db.session.rollback()
                return jsonify({'code': 400, 'message': 'Cannot reduce received quantity'}), 400
            delta = new_total - prev
            if delta > 0:
                ok, msg = add_stock_with_lock(
                    supply_id=int(it.supply_id),
                    quantity=delta,
                    operator_id=uid,
                    reference_type='purchase_order',
                    reference_id=o.id,
                    remarks=f'Stock-in from PO {o.order_no}',
                )
                if not ok:
                    db.session.rollback()
                    return jsonify({'code': 400, 'message': msg}), 400
            it.received_quantity = new_total

            # Sync to plan item if linked.
            if it.plan_item_id:
                pi = ProcurementPlanItem.query.get(it.plan_item_id)
                if pi:
                    pi.received_quantity = min(int(pi.quantity), int(pi.received_quantity or 0) + delta)

        o.status = 'stocked_in'
        o.received_by_id = uid
        o.received_at = datetime.utcnow()
        o.stocked_in_at = datetime.utcnow()

        # Update plan status when all items fully received.
        plan = ProcurementPlan.query.get(o.plan_id)
        if plan:
            items = plan.items
            all_done = items and all(
                int(i.received_quantity or 0) >= int(i.quantity) for i in items
            )
            if all_done:
                plan.status = 'completed'
            elif any(int(i.received_quantity or 0) > 0 for i in items):
                if plan.status == 'ordered':
                    plan.status = 'partial'

        db.session.commit()
        audit_log('po.stocked_in', 'purchase_order', o.id, {'order_no': o.order_no})

        send_notification(
            user_id=int(o.created_by_id),
            title='Stocked in',
            content=f'Warehouse stocked in order [{o.order_no}]. Inventory updated.',
            ntype='procurement',
            related_id=o.id,
        )
        return jsonify({'code': 200, 'message': 'Stocked in', 'data': o.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500

