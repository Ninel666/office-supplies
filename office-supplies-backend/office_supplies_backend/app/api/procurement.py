"""
Procurement Request API - Submit, Approve (State Machine)
"""
from datetime import datetime
from flask import request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.api import procurement_bp
from app.models import (
    ProcurementRequest, ProcurementItem, ApprovalFlow,
    ApprovalHistory, Supply, User, SupplyQuote,
    ProcurementShipment, ProcurementReceipt, ProcurementReceiptLine,
    ProcurementRequestShortfall,
    PurchaseOrder,
)
from app import db
from app.api.notification import send_notification, send_notification_to_role
from app.api.inventory import bulk_add_stock_for_procurement, bulk_deduct_stock_for_procurement
from app.utils.roles import role_str
from app.utils.decorators import purchaser_required, warehouse_required
import uuid


def generate_request_no():
    """Generate request number: PR + date + random 4 chars"""
    date_str = datetime.now().strftime('%Y%m%d')
    random_str = uuid.uuid4().hex[:4].upper()
    return f'PR{date_str}{random_str}'


def _terminal_approval_block(status: int) -> bool:
    """True if request cannot be approved/rejected anymore (fulfillment or closed)."""
    return status in (-1, 30, 90) or status >= 40


def _query_bool(name: str) -> bool:
    """Parse common truthy query values (axios sends 'true'; some clients send '1' or 'True')."""
    raw = request.args.get(name)
    if raw is None:
        return False
    return str(raw).strip().lower() in ('true', '1', 'yes', 'on')


def _internal_user_block_supplier():
    uid = int(get_jwt_identity())
    user = User.query.get(uid)
    if not user:
        return None, (jsonify({'code': 401, 'message': 'User not found'}), 401)
    if role_str(user.role) == 'supplier':
        return None, (jsonify({'code': 403, 'message': 'Not available for supplier accounts'}), 403)
    return user, None


@procurement_bp.route('/requests', methods=['GET'])
@jwt_required()
def get_requests():
    """Get procurement request list"""
    current_user_id = int(get_jwt_identity())
    current_user = User.query.get(current_user_id)
    if not current_user:
        return jsonify({'code': 401, 'message': 'User not found'}), 401

    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status', type=int)
    my_requests = _query_bool('my_requests')
    pending_approval = _query_bool('pending_approval')
    pending_receipt = _query_bool('pending_receipt')
    pending_issue = _query_bool('pending_issue')
    fulfillment_queue = _query_bool('fulfillment_queue')

    query = ProcurementRequest.query
    user_role = role_str(current_user.role)

    # Clients sometimes send my_requests=true on shared layouts. Admins must still see
    # org-wide PRs (e.g. warehouse-submitted requests awaiting admin at status 20).
    oversight_roles = ('admin', 'super_admin', 'warehouse', 'purchaser')
    if user_role == 'employee':
        query = query.filter(ProcurementRequest.requester_id == current_user_id)
    elif my_requests and user_role not in oversight_roles:
        query = query.filter(ProcurementRequest.requester_id == current_user_id)

    awaiting_warehouse_issue = _query_bool('awaiting_warehouse_issue')
    # Warehouse: follow PRs that will need pickup after admin approves (20) or ready now (40).
    # Admin/super_admin must NOT use this flag — it used to filter to 40 only and hid status 20
    # when the frontend sent the same param for every role (empty list after dept approval).
    if awaiting_warehouse_issue and user_role == 'warehouse':
        query = query.filter(ProcurementRequest.status.in_([20, 40]))

    admin_pending_queue = pending_approval and user_role in ('admin', 'super_admin')
    # Avoid impossible AND (e.g. pending_approval => 20 plus fulfillment_queue => 50).
    if pending_receipt and user_role in ('warehouse', 'admin', 'super_admin') and not admin_pending_queue:
        query = query.filter(ProcurementRequest.status == 50)
    if pending_issue and user_role in ('warehouse', 'admin', 'super_admin') and not admin_pending_queue:
        query = query.filter(ProcurementRequest.status == 70)
    # Purchasers do not fulfil employee PRs; only legacy “in transit” PRs may appear here.
    if fulfillment_queue and user_role in ('purchaser', 'admin', 'super_admin') and not admin_pending_queue:
        query = query.filter(ProcurementRequest.status == 50)

    if pending_approval:
        if user_role == 'dept_manager':
            query = query.filter(ProcurementRequest.status == 10)
            query = query.filter(ProcurementRequest.department_id == current_user.department_id)
        elif user_role in ('admin', 'super_admin'):
            # Admins see the whole pre-warehouse approval pipeline (dept + admin review).
            query = query.filter(ProcurementRequest.status.in_([10, 20]))

    if status is not None:
        query = query.filter(ProcurementRequest.status == status)

    pagination = query.order_by(ProcurementRequest.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return jsonify({
        'code': 200, 'message': 'Success',
        'data': {
            'list': [req_row.to_dict() for req_row in pagination.items],
            'total': pagination.total,
            'page': page,
            'pages': pagination.pages
        }
    })


@procurement_bp.route('/requests/<int:request_id>', methods=['GET'])
@jwt_required()
def get_request_detail(request_id):
    """Get request detail including approval history"""
    proc_request = ProcurementRequest.query.get(request_id)
    if not proc_request:
        return jsonify({'code': 404, 'message': 'Request not found'}), 404

    result = proc_request.to_dict()
    result['approval_history'] = [h.to_dict() for h in proc_request.approval_history]
    result['shipments'] = sorted(
        [s.to_dict() for s in proc_request.shipments],
        key=lambda x: x.get('created_at') or '',
        reverse=True,
    )
    result['receipts'] = sorted(
        [r.to_dict() for r in proc_request.receipts],
        key=lambda x: x.get('created_at') or '',
        reverse=True,
    )
    result['shortfalls'] = [s.to_dict() for s in proc_request.shortfalls]

    return jsonify({'code': 200, 'message': 'Success', 'data': result})


@procurement_bp.route('/requests', methods=['POST'])
@jwt_required()
def create_request():
    """
    Create a procurement request.
    Body example:
    {
        "purpose": "Daily office supplies",
        "priority": "medium",
        "expected_date": "2024-01-15",
        "remarks": "Urgent",
        "items": [
            {"supply_id": 1, "quantity": 10},
            {"supply_id": 2, "quantity": 5}
        ]
    }
    """
    current_user_id = int(get_jwt_identity())
    current_user = User.query.get(current_user_id)
    if not current_user:
        return jsonify({'code': 401, 'message': 'User not found'}), 401

    data = request.get_json()

    if not data.get('purpose'):
        return jsonify({'code': 400, 'message': 'Purpose is required'}), 400
    if not data.get('items') or len(data['items']) == 0:
        return jsonify({'code': 400, 'message': 'At least one item is required'}), 400

    try:
        proc_request = ProcurementRequest(
            request_no=generate_request_no(),
            requester_id=current_user_id,
            department_id=current_user.department_id,
            purpose=data['purpose'],
            priority=data.get('priority', 'medium'),
            expected_date=datetime.strptime(data['expected_date'], '%Y-%m-%d').date()
                if data.get('expected_date') else None,
            remarks=data.get('remarks'),
            status=0
        )
        db.session.add(proc_request)
        db.session.flush()

        total_amount = 0
        for item_data in data['items']:
            supply = Supply.query.get(item_data['supply_id'])
            if not supply:
                db.session.rollback()
                return jsonify({'code': 400, 'message': f'Supply ID {item_data["supply_id"]} not found'}), 400

            quantity = item_data['quantity']
            supplier_id = item_data.get('supplier_id')
            unit_price = float(supply.unit_price)

            # If user selected a supplier, use its active quote price.
            if supplier_id:
                quote = SupplyQuote.query.filter_by(
                    supply_id=supply.id,
                    supplier_id=supplier_id,
                    is_active=True
                ).first()
                if quote:
                    unit_price = float(quote.unit_price)
                else:
                    # Backward compatibility for legacy data (single supplier/price on Supply)
                    if supply.supplier_id != supplier_id:
                        db.session.rollback()
                        return jsonify({
                            'code': 400,
                            'message': 'Selected supplier has no active quote for this supply'
                        }), 400
            else:
                # No supplier selected (e.g., employee request). Use the cheapest active quote if available
                # as a budget estimate, without committing to a supplier decision.
                cheapest = SupplyQuote.query.filter_by(
                    supply_id=supply.id,
                    is_active=True
                ).order_by(SupplyQuote.unit_price.asc()).first()
                if cheapest:
                    unit_price = float(cheapest.unit_price)

            subtotal = quantity * unit_price

            item = ProcurementItem(
                request_id=proc_request.id,
                supply_id=supply.id,
                supplier_id=supplier_id,
                quantity=quantity,
                unit_price=unit_price,
                subtotal=subtotal,
                remarks=item_data.get('remarks')
            )
            db.session.add(item)
            total_amount += subtotal

        proc_request.total_amount = total_amount

        # Advance to first approval level via state machine
        flow = ApprovalFlow.query.filter_by(level=0, is_active=True).first()
        if flow and flow.next_level:
            proc_request.status = flow.next_level

        db.session.commit()

        return jsonify({
            'code': 200,
            'message': 'Request submitted successfully',
            'data': proc_request.to_dict()
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'Failed to create request: {str(e)}'}), 500


@procurement_bp.route('/requests/<int:request_id>/approve', methods=['POST'])
@jwt_required()
def approve_request(request_id):
    """
    Approve a procurement request.
    Advances the request to the next state defined in ApprovalFlow.
    Sends a notification to the requester.
    Body: {"comment": "Looks good"}
    """
    current_user_id = int(get_jwt_identity())
    current_user = User.query.get(current_user_id)
    if not current_user:
        return jsonify({'code': 401, 'message': 'User not found'}), 401

    proc_request = ProcurementRequest.query.get(request_id)
    if not proc_request:
        return jsonify({'code': 404, 'message': 'Request not found'}), 404
    if _terminal_approval_block(proc_request.status):
        return jsonify({'code': 400, 'message': 'Request is not pending approval'}), 400

    flow = ApprovalFlow.query.filter_by(level=proc_request.status, is_active=True).first()
    if not flow:
        return jsonify({'code': 400, 'message': 'Approval flow configuration error'}), 400

    user_role = role_str(current_user.role)
    required_role = role_str(flow.required_role)
    _can = (
        user_role == required_role
        or user_role == 'super_admin'
        or (user_role == 'admin' and required_role == 'dept_manager')
    )
    if not _can:
        return jsonify({'code': 403, 'message': 'No approval permission for this step'}), 403

    if user_role == 'dept_manager':
        if proc_request.department_id != current_user.department_id:
            return jsonify({'code': 403, 'message': 'Can only approve your department requests'}), 403

    data = request.get_json() or {}

    try:
        old_status = int(proc_request.status)
        nl = flow.next_level
        new_status = int(nl) if nl is not None else 30
        # Legacy: status 30 meant "completed"; we map that to fulfillment entry 40.
        # After department review (10), next_level must NOT jump straight to 40 — admins
        # filter pending_approval on status 20. Misconfigured flows (NULL/30 after dept) used
        # to skip admin entirely.
        if new_status == 30:
            if old_status == 20:
                new_status = 40
            elif old_status == 10:
                new_status = 20
            else:
                new_status = 40
        proc_request.status = new_status

        history = ApprovalHistory(
            request_id=request_id,
            approver_id=current_user_id,
            from_status=old_status,
            to_status=new_status,
            action='approve',
            comment=data.get('comment', '')
        )
        db.session.add(history)

        # Notify requester
        status_name = ProcurementRequest.STATUS_MAP.get(new_status, 'Updated')
        if new_status == 40:
            req_body = (
                f'Your request [{proc_request.request_no}] has been approved by {current_user.real_name}. '
                f'Status: {status_name}. Warehouse can issue from available stock to your department.'
            )
        elif new_status == 20:
            req_body = (
                f'Your request [{proc_request.request_no}] passed department review '
                f'({current_user.real_name}). Status: {status_name}. '
                f'Awaiting administrator approval before warehouse pickup.'
            )
        else:
            req_body = (
                f'Your request [{proc_request.request_no}] has been updated by {current_user.real_name}. '
                f'Status: {status_name}.'
            )
        send_notification(
            user_id=int(proc_request.requester_id),
            title='Request Approved',
            content=req_body,
            ntype='approval',
            related_id=request_id
        )
        # Warehouse may act only at status 40 (after admin review in default flow).
        if new_status == 40:
            send_notification_to_role(
                'warehouse',
                title='Approved request — issue from stock',
                content=(
                    f'[{proc_request.request_no}] approved. Issue available quantities to the requesting department. '
                    f'Purchasing is driven by inventory levels (alerts / plans), not this request.'
                ),
                ntype='procurement',
                related_id=request_id,
            )

        db.session.commit()

        return jsonify({
            'code': 200,
            'message': 'Approved successfully',
            'data': proc_request.to_dict()
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'Approval failed: {str(e)}'}), 500


@procurement_bp.route('/requests/<int:request_id>/reject', methods=['POST'])
@jwt_required()
def reject_request(request_id):
    """
    Reject a procurement request.
    Sends a notification to the requester with the rejection reason.
    Body: {"comment": "Budget exceeded"}
    """
    current_user_id = int(get_jwt_identity())
    current_user = User.query.get(current_user_id)
    if not current_user:
        return jsonify({'code': 401, 'message': 'User not found'}), 401

    proc_request = ProcurementRequest.query.get(request_id)
    if not proc_request:
        return jsonify({'code': 404, 'message': 'Request not found'}), 404
    if _terminal_approval_block(proc_request.status):
        return jsonify({'code': 400, 'message': 'Request is not pending approval'}), 400

    flow = ApprovalFlow.query.filter_by(level=proc_request.status, is_active=True).first()
    if not flow:
        return jsonify({'code': 400, 'message': 'Approval flow configuration error'}), 400

    user_role = role_str(current_user.role)
    required_role = role_str(flow.required_role)
    _can = (
        user_role == required_role
        or user_role == 'super_admin'
        or (user_role == 'admin' and required_role == 'dept_manager')
    )
    if not _can:
        return jsonify({'code': 403, 'message': 'No approval permission for this step'}), 403

    if user_role == 'dept_manager':
        if proc_request.department_id != current_user.department_id:
            return jsonify({'code': 403, 'message': 'Can only reject your department requests'}), 403

    data = request.get_json() or {}
    if not data.get('comment'):
        return jsonify({'code': 400, 'message': 'Rejection reason is required'}), 400

    try:
        old_status = proc_request.status
        proc_request.status = -1

        history = ApprovalHistory(
            request_id=request_id,
            approver_id=current_user_id,
            from_status=old_status,
            to_status=-1,
            action='reject',
            comment=data['comment']
        )
        db.session.add(history)

        # Notify requester
        send_notification(
            user_id=int(proc_request.requester_id),
            title='Request Rejected',
            content=f'Your request [{proc_request.request_no}] was rejected by {current_user.real_name}. Reason: {data["comment"]}',
            ntype='approval',
            related_id=request_id
        )

        db.session.commit()

        return jsonify({
            'code': 200,
            'message': 'Rejected',
            'data': proc_request.to_dict()
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'Operation failed: {str(e)}'}), 500


@procurement_bp.route('/requests/<int:request_id>/cancel', methods=['POST'])
@jwt_required()
def cancel_request(request_id):
    """Cancel a request (requester only)"""
    current_user_id = get_jwt_identity()

    proc_request = ProcurementRequest.query.get(request_id)
    if not proc_request:
        return jsonify({'code': 404, 'message': 'Request not found'}), 404
    if proc_request.requester_id != int(current_user_id):
        return jsonify({'code': 403, 'message': 'Can only cancel your own request'}), 403
    if proc_request.status in (-1, 30, 90) or proc_request.status >= 40:
        return jsonify({'code': 400, 'message': 'Request can no longer be cancelled'}), 400

    try:
        proc_request.status = -1
        db.session.commit()
        return jsonify({'code': 200, 'message': 'Cancelled'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'Cancel failed: {str(e)}'}), 500


@procurement_bp.route('/requests/<int:request_id>/fulfill-from-stock', methods=['POST'])
@procurement_bp.route('/requests/<int:request_id>/confirm-pickup', methods=['POST'])
@jwt_required()
@warehouse_required
def fulfill_request_from_stock(request_id):
    """
    Confirm pickup / issue from stock: up to min(remaining requested, on-hand) per line.
    Closes the request (90). Records ProcurementRequestShortfall rows for any quantity still owed.
    """
    uid = int(get_jwt_identity())
    proc_request = ProcurementRequest.query.get(request_id)
    if not proc_request:
        return jsonify({'code': 404, 'message': 'Request not found'}), 404
    if proc_request.status != 40:
        return jsonify({'code': 400, 'message': 'Only requests awaiting warehouse pickup (status 40) can be closed this way'}), 400

    item_issues = {}
    movements = []

    for item in proc_request.items:
        need = int(item.quantity) - int(item.quantity_issued_from_stock or 0)
        if need <= 0:
            continue
        supply = Supply.query.get(item.supply_id)
        if not supply:
            continue
        avail = int(supply.stock_quantity)
        to_issue = min(need, avail)
        if to_issue > 0:
            movements.append({'supply_id': item.supply_id, 'quantity': to_issue})
            item_issues[item.id] = to_issue

    if not movements:
        return jsonify({
            'code': 400,
            'message': 'No on-hand stock available for any outstanding quantity. Replenish inventory first; purchasing follows low-stock / min-level rules.',
        }), 400

    dept_name = proc_request.department.name if proc_request.department else ''

    ok, msg = bulk_deduct_stock_for_procurement(
        uid, request_id, proc_request.request_no, dept_name, movements
    )
    if not ok:
        return jsonify({'code': 400, 'message': msg}), 400

    try:
        for item in proc_request.items:
            extra = item_issues.get(item.id)
            if extra:
                item.quantity_issued_from_stock = int(item.quantity_issued_from_stock or 0) + extra

        proc_request.partial_fulfillment = any(
            int(it.quantity_issued_from_stock or 0) < int(it.quantity) for it in proc_request.items
        )
        proc_request.status = 90

        for item in proc_request.items:
            owed = int(item.quantity) - int(item.quantity_issued_from_stock or 0)
            if owed > 0:
                db.session.add(
                    ProcurementRequestShortfall(
                        request_id=proc_request.id,
                        procurement_item_id=item.id,
                        quantity_owed=owed,
                    )
                )

        db.session.commit()

        if proc_request.partial_fulfillment:
            send_notification(
                user_id=int(proc_request.requester_id),
                title='Pickup completed — partial',
                content=(
                    f'[{proc_request.request_no}] Warehouse issued what was available from stock. '
                    f'Outstanding quantities are tracked as shortfalls for replenishment.'
                ),
                ntype='procurement',
                related_id=request_id,
            )
        else:
            send_notification(
                user_id=int(proc_request.requester_id),
                title='Pickup completed',
                content=f'[{proc_request.request_no}] has been fully issued from warehouse stock to {dept_name or "your department"}.',
                ntype='procurement',
                related_id=request_id,
            )

        pr = ProcurementRequest.query.get(request_id)
        return jsonify({'code': 200, 'message': msg, 'data': pr.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500


@procurement_bp.route('/shortfalls', methods=['GET'])
@jwt_required()
@warehouse_required
def list_procurement_shortfalls():
    """Unresolved employee-request shortfalls (warehouse / admin)."""
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 50, type=int), 200)
    q = ProcurementRequestShortfall.query.filter_by(resolved=False).order_by(
        ProcurementRequestShortfall.created_at.desc()
    )
    pagination = q.paginate(page=page, per_page=per_page, error_out=False)
    return jsonify({
        'code': 200,
        'message': 'Success',
        'data': {
            'list': [s.to_dict() for s in pagination.items],
            'total': pagination.total,
            'page': page,
            'pages': pagination.pages,
        },
    })


@procurement_bp.route('/shortfalls/<int:shortfall_id>/resolve', methods=['POST'])
@jwt_required()
@warehouse_required
def resolve_procurement_shortfall(shortfall_id):
    """Mark a shortfall resolved after replenishment / manual fulfillment."""
    sf = ProcurementRequestShortfall.query.get(shortfall_id)
    if not sf:
        return jsonify({'code': 404, 'message': 'Shortfall not found'}), 404
    if sf.resolved:
        return jsonify({'code': 400, 'message': 'Already resolved'}), 400
    sf.resolved = True
    sf.resolved_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'code': 200, 'message': 'Resolved', 'data': sf.to_dict()})


@procurement_bp.route('/track-shipment', methods=['GET'])
@jwt_required()
def track_shipment():
    """Look up a shipment by tracking number (employees, purchaser, warehouse, admin).

    Includes (1) legacy purchaser-registered rows on procurement_request (procurement_shipment),
    and (2) supplier-shipped purchase orders (purchase_order.tracking_no).
    """
    _u, err = _internal_user_block_supplier()
    if err:
        return err
    q = (request.args.get('tracking_no') or '').strip()
    if len(q) < 2:
        return jsonify({'code': 400, 'message': 'tracking_no is required (min 2 characters)'}), 400
    safe = q.replace('%', '').replace('_', '')
    if len(safe) < 2:
        return jsonify({'code': 400, 'message': 'Invalid tracking_no'}), 400

    rows = ProcurementShipment.query.filter(
        ProcurementShipment.tracking_no.like(f'%{safe}%')
    ).order_by(ProcurementShipment.created_at.desc()).limit(30).all()

    out = []
    for sh in rows:
        pr = sh.request
        if not pr:
            continue
        out.append({
            'source': 'procurement_request',
            'shipment': sh.to_dict(),
            'request_id': pr.id,
            'order_id': None,
            'request_no': pr.request_no,
            'status': pr.status,
            'status_name': ProcurementRequest.STATUS_MAP.get(pr.status, 'Unknown'),
            'requester_name': pr.requester.real_name if pr.requester else None,
            'department_name': pr.department.name if pr.department else None,
            'purpose': pr.purpose,
            '_sort_at': sh.created_at or datetime.min,
        })

    po_rows = PurchaseOrder.query.filter(
        PurchaseOrder.tracking_no.isnot(None),
        PurchaseOrder.tracking_no != '',
        PurchaseOrder.tracking_no.like(f'%{safe}%'),
    ).order_by(PurchaseOrder.shipped_at.desc().nulls_last(), PurchaseOrder.updated_at.desc()).limit(
        30
    ).all()

    for o in po_rows:
        supplier_name = o.supplier.name if o.supplier else None
        plan_no = o.plan.plan_no if o.plan else None
        purpose_bits = [x for x in ('Inbound purchase order', supplier_name, plan_no) if x]
        out.append({
            'source': 'purchase_order',
            'shipment': {
                'tracking_no': o.tracking_no,
                'carrier_name': o.carrier_name,
                'registered_by_name': o.shipper.real_name if o.shipper else None,
                'created_at': o.shipped_at.isoformat() if o.shipped_at else None,
            },
            'request_id': None,
            'order_id': o.id,
            'request_no': o.order_no,
            'status': o.status,
            'status_name': PurchaseOrder.STATUS_MAP.get(o.status, str(o.status)),
            'requester_name': o.creator.real_name if o.creator else None,
            'department_name': None,
            'purpose': ' · '.join(purpose_bits) if purpose_bits else 'Inbound purchase order',
            '_sort_at': o.shipped_at or o.updated_at or datetime.min,
        })

    out.sort(key=lambda x: x.get('_sort_at') or datetime.min, reverse=True)
    for row in out:
        row.pop('_sort_at', None)

    return jsonify({'code': 200, 'message': 'Success', 'data': out})


@procurement_bp.route('/requests/<int:request_id>/shipments', methods=['POST'])
@jwt_required()
@purchaser_required
def register_shipment(request_id):
    """Add tracking only for legacy requests already in transit (50). Employee PRs are not purchaser-driven."""
    uid = int(get_jwt_identity())
    proc_request = ProcurementRequest.query.get(request_id)
    if not proc_request:
        return jsonify({'code': 404, 'message': 'Request not found'}), 404
    if proc_request.status != 50:
        return jsonify({
            'code': 400,
            'message': (
                'Tracking can only be added for requests already in transit. '
                'Approved employee requests are fulfilled from warehouse stock; use procurement plans and stock alerts for replenishment.'
            ),
        }), 400

    data = request.get_json() or {}
    tn = (data.get('tracking_no') or '').strip()
    if len(tn) < 2:
        return jsonify({'code': 400, 'message': 'tracking_no is required'}), 400

    try:
        sh = ProcurementShipment(
            request_id=request_id,
            tracking_no=tn,
            carrier_name=(data.get('carrier_name') or '').strip() or None,
            notes=(data.get('notes') or '').strip() or None,
            registered_by_id=uid,
        )
        db.session.add(sh)
        db.session.commit()

        send_notification(
            user_id=int(proc_request.requester_id),
            title='Shipment tracking registered',
            content=(
                f'Your request [{proc_request.request_no}] has tracking number: {tn}. '
                f'You can search it under Track shipment.'
            ),
            ntype='procurement',
            related_id=request_id,
        )
        send_notification_to_role(
            'warehouse',
            title='Goods in transit',
            content=f'[{proc_request.request_no}] tracking {tn} — prepare for receiving.',
            ntype='procurement',
            related_id=request_id,
        )

        return jsonify({'code': 200, 'message': 'Registered', 'data': sh.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500


@procurement_bp.route('/requests/<int:request_id>/receipt', methods=['POST'])
@jwt_required()
@warehouse_required
def submit_goods_receipt(request_id):
    """
    Warehouse: one receiving record per request after arrival.
    Body: { overall_remarks?, shipment_id?, lines: [{procurement_item_id, quantity_received, quality_status, discrepancy_note?}] }
    quality_status: ok | partial | fail — stock-in only for qty>0 and not fail.
    """
    uid = int(get_jwt_identity())
    proc_request = ProcurementRequest.query.get(request_id)
    if not proc_request:
        return jsonify({'code': 404, 'message': 'Request not found'}), 404
    if proc_request.status != 50:
        return jsonify({'code': 400, 'message': 'Receiving is only allowed while request is In transit'}), 400
    if ProcurementReceipt.query.filter_by(request_id=request_id).first():
        return jsonify({'code': 400, 'message': 'A receipt already exists for this request'}), 400

    data = request.get_json() or {}
    lines_in = data.get('lines')
    if not lines_in or not isinstance(lines_in, list):
        return jsonify({'code': 400, 'message': 'lines array is required'}), 400

    item_by_id = {pi.id: pi for pi in proc_request.items}
    seen_pids = set()

    shipment_id = data.get('shipment_id')
    if shipment_id:
        sh = ProcurementShipment.query.filter_by(id=int(shipment_id), request_id=request_id).first()
        if not sh:
            return jsonify({'code': 400, 'message': 'Invalid shipment_id'}), 400

    movements = []
    parsed = []

    for row in lines_in:
        pid = row.get('procurement_item_id')
        if pid in seen_pids:
            return jsonify({'code': 400, 'message': 'Duplicate procurement_item_id in lines'}), 400
        seen_pids.add(pid)
        if pid not in item_by_id:
            return jsonify({'code': 400, 'message': f'Invalid procurement_item_id {pid}'}), 400
        try:
            qty = int(row.get('quantity_received', 0))
        except (TypeError, ValueError):
            return jsonify({'code': 400, 'message': 'quantity_received must be an integer'}), 400
        qs = (row.get('quality_status') or '').strip().lower()
        if qs not in ('ok', 'partial', 'fail'):
            return jsonify({'code': 400, 'message': 'quality_status must be ok, partial, or fail'}), 400
        pi = item_by_id[pid]
        if qty < 0 or qty > pi.quantity * 10:
            return jsonify({'code': 400, 'message': 'quantity_received out of range'}), 400
        note = (row.get('discrepancy_note') or '').strip() or None
        parsed.append((pid, qty, qs, note))
        if qty > 0 and qs != 'fail':
            movements.append({'supply_id': pi.supply_id, 'quantity': qty})

    if seen_pids != set(item_by_id.keys()):
        return jsonify({'code': 400, 'message': 'Provide exactly one line for each request item'}), 400

    if not movements:
        return jsonify({
            'code': 400,
            'message': 'At least one line needs quantity_received > 0 with quality other than fail',
        }), 400

    try:
        receipt = ProcurementReceipt(
            request_id=request_id,
            shipment_id=int(shipment_id) if shipment_id else None,
            inspector_id=uid,
            overall_remarks=(data.get('overall_remarks') or '').strip() or None,
        )
        db.session.add(receipt)
        db.session.flush()

        for pid, qty, qs, note in parsed:
            db.session.add(ProcurementReceiptLine(
                receipt_id=receipt.id,
                procurement_item_id=pid,
                quantity_received=qty,
                quality_status=qs,
                discrepancy_note=note,
            ))

        db.session.flush()
        ok, msg = bulk_add_stock_for_procurement(
            uid, request_id, proc_request.request_no, movements
        )
        if not ok:
            db.session.rollback()
            return jsonify({'code': 400, 'message': msg}), 400

        pr = ProcurementRequest.query.get(request_id)
        pr.status = 70
        db.session.commit()

        receipt_saved = ProcurementReceipt.query.filter_by(request_id=request_id).order_by(
            ProcurementReceipt.created_at.desc()
        ).first()
        send_notification(
            user_id=int(pr.requester_id),
            title='Goods received',
            content=f'[{pr.request_no}] has been received and stocked. Awaiting issue to your department.',
            ntype='procurement',
            related_id=request_id,
        )

        return jsonify({'code': 200, 'message': msg, 'data': receipt_saved.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500


@procurement_bp.route('/requests/<int:request_id>/issue-to-department', methods=['POST'])
@jwt_required()
@warehouse_required
def issue_request_to_department(request_id):
    """Warehouse: stock-out to requesting department and close request (70 → 90)."""
    proc_request = ProcurementRequest.query.get(request_id)
    if not proc_request:
        return jsonify({'code': 404, 'message': 'Request not found'}), 404
    if proc_request.status != 70:
        return jsonify({'code': 400, 'message': 'Issue is only allowed after goods are received and stocked'}), 400

    receipt = (
        ProcurementReceipt.query.filter_by(request_id=request_id)
        .order_by(ProcurementReceipt.created_at.desc())
        .first()
    )
    if not receipt:
        return jsonify({'code': 400, 'message': 'No receipt found for this request'}), 400

    movements = []
    for ln in receipt.lines:
        if ln.quantity_received <= 0 or ln.quality_status == 'fail':
            continue
        pi = ln.procurement_item
        if not pi:
            continue
        movements.append({'supply_id': pi.supply_id, 'quantity': ln.quantity_received})

    if not movements:
        return jsonify({'code': 400, 'message': 'Nothing to issue from receipt lines'}), 400

    uid = int(get_jwt_identity())
    dept_name = proc_request.department.name if proc_request.department else ''

    ok, msg = bulk_deduct_stock_for_procurement(
        uid, request_id, proc_request.request_no, dept_name, movements
    )
    if not ok:
        return jsonify({'code': 400, 'message': msg}), 400

    try:
        pr = ProcurementRequest.query.get(request_id)
        pr.status = 90
        db.session.commit()
        send_notification(
            user_id=int(pr.requester_id),
            title='Supplies issued',
            content=f'[{pr.request_no}] has been issued to {dept_name or "your department"}.',
            ntype='procurement',
            related_id=request_id,
        )
        return jsonify({'code': 200, 'message': msg, 'data': pr.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500


@procurement_bp.route('/approval-flow', methods=['GET'])
@jwt_required()
def get_approval_flow():
    """Get active approval flow configuration"""
    flows = ApprovalFlow.query.filter_by(is_active=True).order_by(ApprovalFlow.level).all()
    return jsonify({'code': 200, 'message': 'Success', 'data': [f.to_dict() for f in flows]})