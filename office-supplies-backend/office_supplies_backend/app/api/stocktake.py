"""
Stocktake API (warehouse role)
Flow: create order -> record actual counts -> submit -> system auto-adjusts stock
"""
import uuid
from datetime import datetime
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models import StocktakeOrder, StocktakeItem, Supply, StockTransaction
from app.utils.decorators import warehouse_required

stocktake_bp = Blueprint('stocktake', __name__)


def generate_order_no():
    date_str = datetime.now().strftime('%Y%m%d')
    random_str = uuid.uuid4().hex[:4].upper()
    return f'ST{date_str}{random_str}'


@stocktake_bp.route('', methods=['GET'])
@jwt_required()
@warehouse_required
def get_stocktakes():
    """Get stocktake order list"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)

    pagination = StocktakeOrder.query.order_by(
        StocktakeOrder.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)

    return jsonify({
        'code': 200, 'message': 'Success',
        'data': {
            'list': [o.to_dict() for o in pagination.items],
            'total': pagination.total,
            'page': page,
            'pages': pagination.pages
        }
    })


@stocktake_bp.route('', methods=['POST'])
@jwt_required()
@warehouse_required
def create_stocktake():
    """
    Create a stocktake order.
    Automatically snapshots the current book quantity for each active supply.
    Optionally pass supply_ids to count specific items only.
    """
    current_user_id = get_jwt_identity()
    data = request.get_json() or {}
    supply_ids = data.get('supply_ids')

    try:
        order = StocktakeOrder(
            order_no=generate_order_no(),
            operator_id=current_user_id,
            remarks=data.get('remarks'),
            status='in_progress'
        )
        db.session.add(order)
        db.session.flush()

        query = Supply.query.filter(Supply.is_active == True)
        if supply_ids:
            query = query.filter(Supply.id.in_(supply_ids))

        for supply in query.all():
            db.session.add(StocktakeItem(
                order_id=order.id,
                supply_id=supply.id,
                book_quantity=supply.stock_quantity
            ))

        db.session.commit()
        return jsonify({'code': 200, 'message': 'Stocktake created', 'data': order.to_dict()})

    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500


@stocktake_bp.route('/<int:order_id>', methods=['GET'])
@jwt_required()
@warehouse_required
def get_stocktake(order_id):
    """Get stocktake order detail"""
    order = StocktakeOrder.query.get(order_id)
    if not order:
        return jsonify({'code': 404, 'message': 'Stocktake not found'}), 404
    return jsonify({'code': 200, 'message': 'Success', 'data': order.to_dict()})


@stocktake_bp.route('/<int:order_id>/items', methods=['PUT'])
@jwt_required()
@warehouse_required
def update_items(order_id):
    """
    Record actual physical counts for each line item.
    Body: {"items": [{"item_id": 1, "actual_quantity": 95, "remarks": "5 missing"}]}
    """
    order = StocktakeOrder.query.get(order_id)
    if not order or order.status != 'in_progress':
        return jsonify({'code': 400, 'message': 'Invalid stocktake order'}), 400

    data = request.get_json()
    for item_data in data.get('items', []):
        item = StocktakeItem.query.get(item_data['item_id'])
        if item and item.order_id == order_id:
            item.actual_quantity = item_data['actual_quantity']
            item.difference = item_data['actual_quantity'] - item.book_quantity
            if 'remarks' in item_data:
                item.remarks = item_data['remarks']

    db.session.commit()
    return jsonify({'code': 200, 'message': 'Items updated', 'data': order.to_dict()})


@stocktake_bp.route('/<int:order_id>/complete', methods=['POST'])
@jwt_required()
@warehouse_required
def complete_stocktake(order_id):
    """
    Submit stocktake results.
    For every item with a discrepancy the system will:
      1. Create an 'adjust' StockTransaction record
      2. Update supply.stock_quantity to the actual physical count
      3. Mark the stocktake order as completed
    """
    current_user_id = get_jwt_identity()
    order = StocktakeOrder.query.get(order_id)
    if not order or order.status != 'in_progress':
        return jsonify({'code': 400, 'message': 'Invalid or already completed'}), 400

    unrecorded = [i for i in order.items if i.actual_quantity is None]
    if unrecorded:
        return jsonify({'code': 400, 'message': f'{len(unrecorded)} items not yet recorded'}), 400

    try:
        for item in order.items:
            if item.difference != 0:
                supply = Supply.query.get(item.supply_id)
                direction = 'surplus' if item.difference > 0 else 'shortage'

                db.session.add(StockTransaction(
                    supply_id=supply.id,
                    transaction_type='adjust',
                    quantity=abs(item.difference),
                    before_quantity=item.book_quantity,
                    after_quantity=item.actual_quantity,
                    reference_type='stocktake',
                    reference_id=order_id,
                    operator_id=current_user_id,
                    remarks=f'Stocktake adjustment: {direction} {abs(item.difference)}'
                ))

                supply.stock_quantity = item.actual_quantity

        order.status = 'completed'
        order.completed_at = datetime.utcnow()
        db.session.commit()

        return jsonify({'code': 200, 'message': 'Stocktake completed', 'data': order.to_dict()})

    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': str(e)}), 500