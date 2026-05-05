"""
Inventory Management API - Stock In/Out with Concurrent Lock Control
Core Algorithm: MySQL Pessimistic Lock + Redis Distributed Lock
"""
from datetime import datetime, timedelta
from flask import request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.api import inventory_bp
from app.models import Supply, StockTransaction, StockAlert, User
from app import db, redis_client
from app.utils.decorators import warehouse_required
import time


class StockLock:
    """
    Stock Lock Service
    Dual lock mechanism: Redis SET NX + MySQL FOR UPDATE
    """

    LOCK_PREFIX = 'stock_lock:'
    LOCK_TIMEOUT = 10  # seconds

    @staticmethod
    def acquire_redis_lock(supply_id: int, timeout: int = None) -> bool:
        """
        Acquire Redis distributed lock.
        Uses SET NX to prevent concurrent issues in a distributed environment.
        """
        if timeout is None:
            timeout = StockLock.LOCK_TIMEOUT
        lock_key = f'{StockLock.LOCK_PREFIX}{supply_id}'
        lock_value = str(time.time())
        result = redis_client.set(lock_key, lock_value, nx=True, ex=timeout)
        return result is not None

    @staticmethod
    def release_redis_lock(supply_id: int):
        """Release Redis lock"""
        lock_key = f'{StockLock.LOCK_PREFIX}{supply_id}'
        redis_client.delete(lock_key)


def _record_restock_reminder_on_insufficient_out(
    supply_id: int,
    supply_name: str,
    current_qty: int,
    requested_qty: int,
    min_level: int,
    max_level: int,
) -> None:
    """
    When stock-out fails because quantity > on-hand stock, remind warehouse & purchasing.
    Creates or updates an unresolved StockAlert and sends in-app notifications.
    Caller must have rolled back any FOR UPDATE transaction on supply first.
    """
    from app.api.notification import send_notification_to_role

    shortfall = max(0, requested_qty - current_qty)
    fill_to_max = max(0, (max_level or 0) - current_qty)
    suggested = max(shortfall, fill_to_max) if (shortfall or fill_to_max) else shortfall

    existing = StockAlert.query.filter_by(supply_id=supply_id, is_resolved=False).first()
    if not existing:
        alert_type = 'out_of_stock' if current_qty <= 0 else 'low_stock'
        db.session.add(
            StockAlert(
                supply_id=supply_id,
                alert_type=alert_type,
                current_stock=current_qty,
                threshold=min_level,
                suggested_quantity=suggested if suggested > 0 else None,
            )
        )
    else:
        if suggested > 0 and (
            existing.suggested_quantity is None or existing.suggested_quantity < suggested
        ):
            existing.suggested_quantity = suggested

    content = (
        f'[{supply_name}] stock-out could not be completed: {requested_qty} requested, '
        f'{current_qty} available (short by {shortfall}). '
        f'Please replenish; suggested order quantity: at least {suggested if suggested > 0 else shortfall}.'
    )
    send_notification_to_role(
        'warehouse',
        title='Restock needed',
        content=content,
        ntype='stock_alert',
        related_id=supply_id,
    )
    send_notification_to_role(
        'purchaser',
        title='Restock needed',
        content=content,
        ntype='stock_alert',
        related_id=supply_id,
    )
    db.session.commit()


def deduct_stock_with_lock(supply_id: int, quantity: int, operator_id: int,
                           reference_type: str = None, reference_id: int = None,
                           remarks: str = None) -> tuple:
    """
    Stock deduction with dual-lock protection (three-step atomic operation).

    Flow:
      1. Acquire Redis distributed lock  (outer lock)
      2. SELECT ... FOR UPDATE           (MySQL pessimistic row lock)
      3. Check stock -> deduct -> record transaction
      4. Commit, then release Redis lock

    Returns: (success: bool, message: str)
    """
    if not StockLock.acquire_redis_lock(supply_id):
        return False, 'System busy, please try again later (lock acquisition failed)'

    try:
        supply = db.session.query(Supply).filter(
            Supply.id == supply_id
        ).with_for_update().first()

        if not supply:
            db.session.rollback()
            return False, 'Supply not found'

        if supply.stock_quantity < quantity:
            cur = int(supply.stock_quantity)
            req = int(quantity)
            name = supply.name
            sid = supply.id
            min_l = int(supply.min_stock_level or 0)
            max_l = int(supply.max_stock_level or 0)
            db.session.rollback()
            notified = False
            try:
                _record_restock_reminder_on_insufficient_out(
                    sid, name, cur, req, min_l, max_l
                )
                notified = True
            except Exception:
                db.session.rollback()
            msg = f'Insufficient stock. Only {cur} available (requested {req}).'
            if notified:
                msg += ' Warehouse and purchasing have been notified to restock.'
            return False, msg

        before_qty = supply.stock_quantity
        after_qty = before_qty - quantity

        # Step 1: update stock
        supply.stock_quantity = after_qty

        # Step 2: record transaction
        transaction = StockTransaction(
            supply_id=supply_id,
            transaction_type='out',
            quantity=quantity,
            before_quantity=before_qty,
            after_quantity=after_qty,
            reference_type=reference_type,
            reference_id=reference_id,
            operator_id=operator_id,
            remarks=remarks or 'Stock out'
        )
        db.session.add(transaction)

        # Step 3: trigger alert if below threshold
        if after_qty <= supply.min_stock_level:
            existing_alert = StockAlert.query.filter_by(
                supply_id=supply_id, is_resolved=False
            ).first()
            if not existing_alert:
                alert_type = 'out_of_stock' if after_qty == 0 else 'low_stock'
                alert = StockAlert(
                    supply_id=supply_id,
                    alert_type=alert_type,
                    current_stock=after_qty,
                    threshold=supply.min_stock_level,
                    suggested_quantity=supply.max_stock_level - after_qty
                )
                db.session.add(alert)

                # Notify warehouse staff and purchasers
                from app.api.notification import send_notification_to_role
                msg = f'Supply [{supply.name}] is {"out of stock" if after_qty == 0 else "running low"} (stock: {after_qty})'
                send_notification_to_role('warehouse', title='Stock Alert', content=msg, ntype='stock_alert', related_id=supply_id)
                send_notification_to_role('purchaser', title='Stock Alert', content=msg, ntype='stock_alert', related_id=supply_id)

        db.session.commit()
        return True, f'Stock out successful. Remaining: {after_qty}'

    except Exception as e:
        db.session.rollback()
        return False, 'Stock out could not be completed. Please try again.'

    finally:
        StockLock.release_redis_lock(supply_id)


def add_stock_with_lock(supply_id: int, quantity: int, operator_id: int,
                        reference_type: str = None, reference_id: int = None,
                        remarks: str = None) -> tuple:
    """Stock in with dual-lock protection."""
    if not StockLock.acquire_redis_lock(supply_id):
        return False, 'System busy, please try again later'

    try:
        supply = db.session.query(Supply).filter(
            Supply.id == supply_id
        ).with_for_update().first()

        if not supply:
            db.session.rollback()
            return False, 'Supply not found'

        before_qty = supply.stock_quantity
        after_qty = before_qty + quantity

        supply.stock_quantity = after_qty

        transaction = StockTransaction(
            supply_id=supply_id,
            transaction_type='in',
            quantity=quantity,
            before_quantity=before_qty,
            after_quantity=after_qty,
            reference_type=reference_type,
            reference_id=reference_id,
            operator_id=operator_id,
            remarks=remarks or 'Stock in'
        )
        db.session.add(transaction)

        # Resolve existing alerts if stock recovers above threshold
        if after_qty > supply.min_stock_level:
            alerts = StockAlert.query.filter_by(
                supply_id=supply_id, is_resolved=False
            ).all()
            for alert in alerts:
                alert.is_resolved = True
                alert.resolved_at = datetime.utcnow()
                alert.resolved_by = operator_id

        db.session.commit()
        return True, f'Stock in successful. Current stock: {after_qty}'

    except Exception as e:
        db.session.rollback()
        return False, 'Stock in could not be completed. Please try again.'

    finally:
        StockLock.release_redis_lock(supply_id)


def bulk_add_stock_for_procurement(operator_id: int, request_id: int, request_no: str,
                                   movements: list) -> tuple:
    """
    Record multiple stock-ins for one procurement receipt in a single commit.
    movements: [{'supply_id': int, 'quantity': int}, ...] with quantity > 0
    """
    from collections import defaultdict

    agg = defaultdict(int)
    for m in movements:
        sid = int(m['supply_id'])
        qty = int(m['quantity'])
        if qty > 0:
            agg[sid] += qty
    if not agg:
        return True, 'OK'

    supply_ids = sorted(agg.keys())
    acquired = []
    try:
        for sid in supply_ids:
            if not StockLock.acquire_redis_lock(sid):
                for x in acquired:
                    StockLock.release_redis_lock(x)
                return False, 'System busy, please try again'
            acquired.append(sid)

        supplies = db.session.query(Supply).filter(
            Supply.id.in_(supply_ids)
        ).order_by(Supply.id).with_for_update().all()
        smap = {s.id: s for s in supplies}
        if len(smap) != len(supply_ids):
            db.session.rollback()
            return False, 'One or more supplies not found'

        for sid in supply_ids:
            qty = agg[sid]
            supply = smap[sid]
            before_qty = supply.stock_quantity
            after_qty = before_qty + qty
            supply.stock_quantity = after_qty
            db.session.add(StockTransaction(
                supply_id=sid,
                transaction_type='in',
                quantity=qty,
                before_quantity=before_qty,
                after_quantity=after_qty,
                reference_type='procurement_request',
                reference_id=request_id,
                operator_id=operator_id,
                remarks=f'Receipt stock-in — {request_no}'
            ))
            if after_qty > supply.min_stock_level:
                for alert in StockAlert.query.filter_by(supply_id=sid, is_resolved=False).all():
                    alert.is_resolved = True
                    alert.resolved_at = datetime.utcnow()
                    alert.resolved_by = operator_id

        db.session.commit()
        return True, 'Stock in recorded'
    except Exception:
        db.session.rollback()
        return False, 'Stock in could not be completed'
    finally:
        for sid in acquired:
            StockLock.release_redis_lock(sid)


def bulk_deduct_stock_for_procurement(operator_id: int, request_id: int, request_no: str,
                                      department_name: str, movements: list) -> tuple:
    """
    Issue stock to requesting department (multiple lines, single commit).
    movements: [{'supply_id': int, 'quantity': int}, ...]
    """
    from collections import defaultdict

    agg = defaultdict(int)
    for m in movements:
        sid = int(m['supply_id'])
        qty = int(m['quantity'])
        if qty > 0:
            agg[sid] += qty
    if not agg:
        return True, 'OK'

    supply_ids = sorted(agg.keys())
    acquired = []
    try:
        for sid in supply_ids:
            if not StockLock.acquire_redis_lock(sid):
                for x in acquired:
                    StockLock.release_redis_lock(x)
                return False, 'System busy, please try again'
            acquired.append(sid)

        supplies = db.session.query(Supply).filter(
            Supply.id.in_(supply_ids)
        ).order_by(Supply.id).with_for_update().all()
        smap = {s.id: s for s in supplies}
        if len(smap) != len(supply_ids):
            db.session.rollback()
            return False, 'One or more supplies not found'

        for sid, qty in agg.items():
            supply = smap[sid]
            if supply.stock_quantity < qty:
                db.session.rollback()
                return False, (
                    f'[{supply.name}] insufficient stock (need {qty}, have {supply.stock_quantity})'
                )

        from app.api.notification import send_notification_to_role

        for sid, qty in agg.items():
            supply = smap[sid]
            before_qty = supply.stock_quantity
            after_qty = before_qty - qty
            supply.stock_quantity = after_qty
            db.session.add(StockTransaction(
                supply_id=sid,
                transaction_type='out',
                quantity=qty,
                before_quantity=before_qty,
                after_quantity=after_qty,
                reference_type='procurement_request',
                reference_id=request_id,
                operator_id=operator_id,
                remarks=f'Issue to {department_name or "department"} — {request_no}'
            ))
            if after_qty <= supply.min_stock_level:
                existing_alert = StockAlert.query.filter_by(
                    supply_id=sid, is_resolved=False
                ).first()
                if not existing_alert:
                    alert_type = 'out_of_stock' if after_qty == 0 else 'low_stock'
                    db.session.add(StockAlert(
                        supply_id=sid,
                        alert_type=alert_type,
                        current_stock=after_qty,
                        threshold=supply.min_stock_level,
                        suggested_quantity=max(0, (supply.max_stock_level or 0) - after_qty)
                    ))
                    msg = (
                        f'Supply [{supply.name}] is '
                        f'{"out of stock" if after_qty == 0 else "running low"} (stock: {after_qty})'
                    )
                    send_notification_to_role(
                        'warehouse', title='Stock Alert', content=msg,
                        ntype='stock_alert', related_id=sid
                    )
                    send_notification_to_role(
                        'purchaser', title='Stock Alert', content=msg,
                        ntype='stock_alert', related_id=sid
                    )

        db.session.commit()
        return True, 'Issued to department'
    except Exception:
        db.session.rollback()
        return False, 'Stock out could not be completed'
    finally:
        for sid in acquired:
            StockLock.release_redis_lock(sid)


def apply_stock_adjustment(
    supply_id: int, quantity_delta: int, operator_id: int, reason: str
) -> tuple:
    """
    Signed stock adjustment (transaction_type=adjust). quantity_delta may be negative.
    """
    from app.api.notification import send_notification_to_role

    reason = (reason or '').strip()
    if quantity_delta == 0:
        return False, 'quantity_delta cannot be 0'
    if len(reason) < 3:
        return False, 'reason is required (at least 3 characters)'

    if not StockLock.acquire_redis_lock(supply_id):
        return False, 'System busy, please try again later'

    try:
        supply = db.session.query(Supply).filter(
            Supply.id == supply_id
        ).with_for_update().first()

        if not supply:
            db.session.rollback()
            return False, 'Supply not found'

        before_qty = int(supply.stock_quantity)
        after_qty = before_qty + int(quantity_delta)
        if after_qty < 0:
            db.session.rollback()
            return (
                False,
                f'Adjustment would make stock negative (current {before_qty}, delta {quantity_delta})',
            )

        supply.stock_quantity = after_qty
        remark = f'{quantity_delta:+d} {reason}'[:255]
        db.session.add(
            StockTransaction(
                supply_id=supply_id,
                transaction_type='adjust',
                quantity=abs(int(quantity_delta)),
                before_quantity=before_qty,
                after_quantity=after_qty,
                reference_type='adjustment',
                reference_id=None,
                operator_id=operator_id,
                remarks=remark,
            )
        )

        if after_qty > supply.min_stock_level:
            for alert in StockAlert.query.filter_by(
                supply_id=supply_id, is_resolved=False
            ).all():
                alert.is_resolved = True
                alert.resolved_at = datetime.utcnow()
                alert.resolved_by = operator_id
        elif after_qty <= supply.min_stock_level:
            existing_alert = StockAlert.query.filter_by(
                supply_id=supply_id, is_resolved=False
            ).first()
            if not existing_alert:
                alert_type = 'out_of_stock' if after_qty == 0 else 'low_stock'
                db.session.add(
                    StockAlert(
                        supply_id=supply_id,
                        alert_type=alert_type,
                        current_stock=after_qty,
                        threshold=supply.min_stock_level,
                        suggested_quantity=max(
                            0, (supply.max_stock_level or 0) - after_qty
                        ),
                    )
                )
                msg = (
                    f'Supply [{supply.name}] is '
                    f'{"out of stock" if after_qty == 0 else "running low"} (stock: {after_qty})'
                )
                send_notification_to_role(
                    'warehouse',
                    title='Stock Alert',
                    content=msg,
                    ntype='stock_alert',
                    related_id=supply_id,
                )
                send_notification_to_role(
                    'purchaser',
                    title='Stock Alert',
                    content=msg,
                    ntype='stock_alert',
                    related_id=supply_id,
                )

        db.session.commit()
        return True, f'Adjusted. Current stock: {after_qty}'

    except Exception:
        db.session.rollback()
        return False, 'Adjustment could not be completed. Please try again.'

    finally:
        StockLock.release_redis_lock(supply_id)


# ==================== API Routes ====================

@inventory_bp.route('/stock-in', methods=['POST'])
@jwt_required()
@warehouse_required
def stock_in():
    """
    Stock in operation.
    Body: {"supply_id": 1, "quantity": 100, "remarks": "Purchase arrival"}
    """
    current_user_id = get_jwt_identity()
    data = request.get_json()

    supply_id = data.get('supply_id')
    quantity = data.get('quantity')

    if not supply_id or not quantity:
        return jsonify({'code': 400, 'message': 'supply_id and quantity are required'}), 400
    if quantity <= 0:
        return jsonify({'code': 400, 'message': 'Quantity must be greater than 0'}), 400

    success, message = add_stock_with_lock(
        supply_id=supply_id,
        quantity=quantity,
        operator_id=current_user_id,
        remarks=data.get('remarks')
    )

    if success:
        return jsonify({'code': 200, 'message': message})
    return jsonify({'code': 400, 'message': message}), 400


@inventory_bp.route('/stock-out', methods=['POST'])
@jwt_required()
@warehouse_required
def stock_out():
    """
    Stock out operation.
    Body: {"supply_id": 1, "quantity": 10, "remarks": "Issued to dept"}
    """
    current_user_id = get_jwt_identity()
    data = request.get_json()

    supply_id = data.get('supply_id')
    quantity = data.get('quantity')

    if not supply_id or not quantity:
        return jsonify({'code': 400, 'message': 'supply_id and quantity are required'}), 400
    if quantity <= 0:
        return jsonify({'code': 400, 'message': 'Quantity must be greater than 0'}), 400

    success, message = deduct_stock_with_lock(
        supply_id=supply_id,
        quantity=quantity,
        operator_id=current_user_id,
        remarks=data.get('remarks')
    )

    if success:
        return jsonify({'code': 200, 'message': message})
    return jsonify({'code': 400, 'message': message}), 400


@inventory_bp.route('/adjust', methods=['POST'])
@jwt_required()
@warehouse_required
def stock_adjust():
    """
    Warehouse adjustment (count correction, write-off, etc.).
    Body: { "supply_id": 1, "quantity_delta": -3, "reason": "..." }
    quantity_delta: positive adds stock, negative removes.
    """
    uid = int(get_jwt_identity())
    data = request.get_json() or {}
    supply_id = data.get('supply_id')
    quantity_delta = data.get('quantity_delta')
    reason = data.get('reason')

    if supply_id is None or quantity_delta is None:
        return jsonify({
            'code': 400,
            'message': 'supply_id and quantity_delta are required',
        }), 400
    try:
        quantity_delta = int(quantity_delta)
    except (TypeError, ValueError):
        return jsonify({'code': 400, 'message': 'quantity_delta must be an integer'}), 400

    success, message = apply_stock_adjustment(
        supply_id=int(supply_id),
        quantity_delta=quantity_delta,
        operator_id=uid,
        reason=reason or '',
    )
    if success:
        return jsonify({'code': 200, 'message': message})
    return jsonify({'code': 400, 'message': message}), 400


@inventory_bp.route('/transactions', methods=['GET'])
@jwt_required()
def get_transactions():
    """Get stock transaction list"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    supply_id = request.args.get('supply_id', type=int)
    transaction_type = request.args.get('type')

    query = StockTransaction.query

    if supply_id:
        query = query.filter(StockTransaction.supply_id == supply_id)
    if transaction_type:
        query = query.filter(StockTransaction.transaction_type == transaction_type)

    pagination = query.order_by(StockTransaction.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return jsonify({
        'code': 200, 'message': 'Success',
        'data': {
            'list': [t.to_dict() for t in pagination.items],
            'total': pagination.total,
            'page': page,
            'pages': pagination.pages
        }
    })


@inventory_bp.route('/alerts', methods=['GET'])
@jwt_required()
def get_alerts():
    """Get stock alerts"""
    is_resolved = request.args.get('is_resolved', type=lambda v: v.lower() == 'true', default=False)

    query = StockAlert.query.filter(StockAlert.is_resolved == is_resolved)
    alerts = query.order_by(StockAlert.created_at.desc()).all()

    return jsonify({'code': 200, 'message': 'Success', 'data': [a.to_dict() for a in alerts]})


@inventory_bp.route('/alerts/<int:alert_id>/resolve', methods=['POST'])
@jwt_required()
@warehouse_required
def resolve_alert(alert_id):
    """Resolve a stock alert"""
    current_user_id = get_jwt_identity()

    alert = StockAlert.query.get(alert_id)
    if not alert:
        return jsonify({'code': 404, 'message': 'Alert not found'}), 404

    alert.is_resolved = True
    alert.resolved_at = datetime.utcnow()
    alert.resolved_by = current_user_id
    db.session.commit()

    return jsonify({'code': 200, 'message': 'Alert resolved'})


@inventory_bp.route('/low-stock', methods=['GET'])
@jwt_required()
def get_low_stock_supplies():
    """
    Get low-stock supplies with suggested reorder quantity.
    Uses sliding average method to calculate safety stock.
    Formula: safety_stock = avg_daily_consumption * lead_time_days
    """
    supplies = Supply.query.filter(
        Supply.is_active == True,
        Supply.stock_quantity <= Supply.min_stock_level
    ).all()

    result = []
    for supply in supplies:
        avg_consumption = calculate_avg_consumption(supply.id)
        safety_stock = avg_consumption * supply.lead_time_days
        result.append({
            **supply.to_dict(),
            'avg_daily_consumption': round(avg_consumption, 2),
            'safety_stock': round(safety_stock, 2),
            'suggested_order_qty': max(0, supply.max_stock_level - supply.stock_quantity)
        })

    return jsonify({'code': 200, 'message': 'Success', 'data': result})


def calculate_avg_consumption(supply_id: int, days: int = 30) -> float:
    """
    Sliding average consumption.
    Formula: total stock-out in last N days / N
    """
    start_date = datetime.now().date() - timedelta(days=days)
    result = db.session.query(
        db.func.coalesce(db.func.sum(StockTransaction.quantity), 0)
    ).filter(
        StockTransaction.supply_id == supply_id,
        StockTransaction.transaction_type == 'out',
        StockTransaction.created_at >= start_date
    ).scalar()
    return float(result) / days if result else 0.0


@inventory_bp.route('/statistics', methods=['GET'])
@jwt_required()
def get_inventory_statistics():
    """Get overall inventory statistics"""
    total_value = db.session.query(
        db.func.sum(Supply.stock_quantity * Supply.unit_price)
    ).filter(Supply.is_active == True).scalar() or 0

    return jsonify({
        'code': 200, 'message': 'Success',
        'data': {
            'total_supplies': Supply.query.filter(Supply.is_active == True).count(),
            'low_stock_count': Supply.query.filter(
                Supply.is_active == True,
                Supply.stock_quantity <= Supply.min_stock_level
            ).count(),
            'out_of_stock_count': Supply.query.filter(
                Supply.is_active == True,
                Supply.stock_quantity == 0
            ).count(),
            'unresolved_alerts': StockAlert.query.filter(StockAlert.is_resolved == False).count(),
            'total_inventory_value': float(total_value)
        }
    })