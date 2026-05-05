"""
Reports & Statistics API
- Department procurement cost ranking
- Procurement amount trend (last N days)
- Inventory turnover rate
- Category stock value distribution
- Request status distribution
- Stock in/out flow comparison
- Supplier ranking
"""
from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from sqlalchemy import func
from app import db
from app.models import (
    ProcurementRequest, Supply, Department,
    StockTransaction, Category, Supplier, ProcurementPlan
)
from app.utils.decorators import roles_required

reports_bp = Blueprint('reports', __name__)


@reports_bp.route('/department-cost', methods=['GET'])
@jwt_required()
@roles_required('admin', 'super_admin', 'purchaser', 'warehouse')
def department_cost():
    """
    Procurement cost ranking by department.
    Returns data formatted for ECharts bar chart.
    """
    days = request.args.get('days', 30, type=int)
    start_date = datetime.now() - timedelta(days=days)

    result = db.session.query(
        Department.name,
        func.coalesce(func.sum(ProcurementRequest.total_amount), 0).label('total')
    ).outerjoin(
        ProcurementRequest,
        db.and_(
            ProcurementRequest.department_id == Department.id,
            ProcurementRequest.status.in_([30, 90]),
            ProcurementRequest.created_at >= start_date
        )
    ).group_by(Department.id, Department.name).all()

    result_sorted = sorted(result, key=lambda x: float(x.total), reverse=True)

    return jsonify({
        'code': 200, 'message': 'Success',
        'data': {
            'categories': [r.name for r in result_sorted],
            'values': [float(r.total) for r in result_sorted],
            'period_days': days
        }
    })


@reports_bp.route('/procurement-trend', methods=['GET'])
@jwt_required()
@roles_required('admin', 'super_admin', 'purchaser', 'warehouse')
def procurement_trend():
    """
    Daily procurement amount trend for the last N days.
    Returns data formatted for ECharts line chart.
    """
    days = request.args.get('days', 30, type=int)
    dates, values = [], []

    for i in range(days - 1, -1, -1):
        day = (datetime.now() - timedelta(days=i)).date()
        total = db.session.query(
            func.coalesce(func.sum(ProcurementRequest.total_amount), 0)
        ).filter(
            ProcurementRequest.status.in_([30, 90]),
            func.date(ProcurementRequest.created_at) == day
        ).scalar()
        dates.append(day.strftime('%m-%d'))
        values.append(float(total))

    return jsonify({'code': 200, 'message': 'Success', 'data': {'dates': dates, 'values': values}})


@reports_bp.route('/inventory-turnover', methods=['GET'])
@jwt_required()
@roles_required('admin', 'super_admin', 'warehouse', 'purchaser')
def inventory_turnover():
    """
    Inventory turnover rate per supply item.
    Formula: turnover_rate = total_out_last_30_days / current_stock
    Higher rate means faster consumption - prioritise restocking.
    """
    supplies = Supply.query.filter(Supply.is_active == True).all()
    start_date = datetime.now() - timedelta(days=30)

    result = []
    for supply in supplies:
        out_qty = db.session.query(
            func.coalesce(func.sum(StockTransaction.quantity), 0)
        ).filter(
            StockTransaction.supply_id == supply.id,
            StockTransaction.transaction_type == 'out',
            StockTransaction.created_at >= start_date
        ).scalar()

        current_stock = supply.stock_quantity
        turnover_rate = round(float(out_qty) / current_stock, 2) if current_stock > 0 else None

        result.append({
            'supply_id': supply.id,
            'supply_name': supply.name,
            'current_stock': current_stock,
            'out_30days': int(out_qty),
            'turnover_rate': turnover_rate,
            'category_name': supply.category.name if supply.category else None
        })

    result.sort(key=lambda x: x['turnover_rate'] if x['turnover_rate'] is not None else -1, reverse=True)
    return jsonify({'code': 200, 'message': 'Success', 'data': result[:20]})


@reports_bp.route('/category-distribution', methods=['GET'])
@jwt_required()
def category_distribution():
    """
    Stock value distribution by category.
    Returns data formatted for ECharts pie chart.
    """
    result = db.session.query(
        Category.name,
        func.coalesce(
            func.sum(Supply.stock_quantity * Supply.unit_price), 0
        ).label('value')
    ).outerjoin(
        Supply,
        db.and_(Supply.category_id == Category.id, Supply.is_active == True)
    ).group_by(Category.id, Category.name).all()

    pie_data = [{'name': r.name, 'value': float(r.value)} for r in result if float(r.value) > 0]
    return jsonify({'code': 200, 'message': 'Success', 'data': pie_data})


@reports_bp.route('/request-status-distribution', methods=['GET'])
@jwt_required()
@roles_required('admin', 'super_admin', 'purchaser', 'warehouse')
def request_status_distribution():
    """Request count grouped by status - for pie/bar chart"""
    STATUS_MAP = {0: 'Submitted', 10: 'Dept Review', 20: 'Admin Review', 30: 'Completed', -1: 'Rejected'}

    result = db.session.query(
        ProcurementRequest.status,
        func.count(ProcurementRequest.id).label('count')
    ).group_by(ProcurementRequest.status).all()

    pie_data = [{'name': STATUS_MAP.get(r.status, 'Unknown'), 'value': r.count} for r in result]
    return jsonify({'code': 200, 'message': 'Success', 'data': pie_data})


@reports_bp.route('/stock-flow', methods=['GET'])
@jwt_required()
@roles_required('warehouse', 'admin', 'super_admin')
def stock_flow():
    """
    Daily stock-in vs stock-out quantity comparison for the last N days.
    Returns data formatted for ECharts dual-line chart.
    """
    days = request.args.get('days', 14, type=int)
    dates, in_values, out_values = [], [], []

    for i in range(days - 1, -1, -1):
        day = (datetime.now() - timedelta(days=i)).date()

        in_qty = db.session.query(
            func.coalesce(func.sum(StockTransaction.quantity), 0)
        ).filter(
            StockTransaction.transaction_type == 'in',
            func.date(StockTransaction.created_at) == day
        ).scalar()

        out_qty = db.session.query(
            func.coalesce(func.sum(StockTransaction.quantity), 0)
        ).filter(
            StockTransaction.transaction_type == 'out',
            func.date(StockTransaction.created_at) == day
        ).scalar()

        dates.append(day.strftime('%m-%d'))
        in_values.append(int(in_qty))
        out_values.append(int(out_qty))

    return jsonify({
        'code': 200, 'message': 'Success',
        'data': {'dates': dates, 'in_values': in_values, 'out_values': out_values}
    })


@reports_bp.route('/supplier-ranking', methods=['GET'])
@jwt_required()
@roles_required('purchaser', 'admin', 'super_admin', 'warehouse')
def supplier_ranking():
    """Supplier ranking by total completed procurement amount"""
    days = request.args.get('days', 90, type=int)
    start_date = datetime.now() - timedelta(days=days)

    result = db.session.query(
        Supplier.name,
        func.count(ProcurementPlan.id).label('order_count'),
        func.coalesce(func.sum(ProcurementPlan.total_amount), 0).label('total_amount')
    ).outerjoin(
        ProcurementPlan,
        db.and_(
            ProcurementPlan.supplier_id == Supplier.id,
            ProcurementPlan.status == 'completed',
            ProcurementPlan.created_at >= start_date
        )
    ).filter(Supplier.is_active == True).group_by(Supplier.id, Supplier.name).all()

    result_sorted = sorted(result, key=lambda x: float(x.total_amount), reverse=True)

    return jsonify({
        'code': 200, 'message': 'Success',
        'data': [
            {'supplier_name': r.name, 'order_count': r.order_count, 'total_amount': float(r.total_amount)}
            for r in result_sorted
        ]
    })