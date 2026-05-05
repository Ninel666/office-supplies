"""
Admin API - Department, Approval Flow, Dashboard
"""
from flask import request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.api import admin_bp
from app.models import (
    Department, User, Supply, ProcurementRequest,
    ApprovalFlow, StockAlert, Category, Supplier, SupplyQuote, SupplierProductRequest,
    SupplyFeedback, AuditLog,
)
from app import db
from app.utils.decorators import admin_required, super_admin_required
from app.utils.roles import role_str


# ==================== Department Management ====================

@admin_bp.route('/departments', methods=['GET'])
@jwt_required()
def get_departments():
    """Get all departments"""
    departments = Department.query.all()
    return jsonify({
        'code': 200,
        'message': 'Success',
        'data': [d.to_dict() for d in departments]
    })


@admin_bp.route('/departments', methods=['POST'])
@jwt_required()
@admin_required
def create_department():
    """Create department"""
    data = request.get_json()
    if not data.get('name'):
        return jsonify({'code': 400, 'message': 'Department name is required'}), 400
    if Department.query.filter_by(name=data['name']).first():
        return jsonify({'code': 400, 'message': 'Department already exists'}), 400

    department = Department(name=data['name'], description=data.get('description'))
    db.session.add(department)
    db.session.commit()
    return jsonify({'code': 200, 'message': 'Created successfully', 'data': department.to_dict()})


@admin_bp.route('/departments/<int:dept_id>', methods=['PUT'])
@jwt_required()
@admin_required
def update_department(dept_id):
    """Update department"""
    department = Department.query.get(dept_id)
    if not department:
        return jsonify({'code': 404, 'message': 'Department not found'}), 404

    data = request.get_json()
    if 'name' in data:
        existing = Department.query.filter(
            Department.name == data['name'], Department.id != dept_id
        ).first()
        if existing:
            return jsonify({'code': 400, 'message': 'Department name already exists'}), 400
        department.name = data['name']
    if 'description' in data:
        department.description = data['description']

    db.session.commit()
    return jsonify({'code': 200, 'message': 'Updated successfully', 'data': department.to_dict()})


@admin_bp.route('/departments/<int:dept_id>', methods=['DELETE'])
@jwt_required()
@admin_required
def delete_department(dept_id):
    """Delete department"""
    department = Department.query.get(dept_id)
    if not department:
        return jsonify({'code': 404, 'message': 'Department not found'}), 404
    if department.users.count() > 0:
        return jsonify({'code': 400, 'message': 'Cannot delete department with employees'}), 400

    db.session.delete(department)
    db.session.commit()
    return jsonify({'code': 200, 'message': 'Deleted successfully'})


# ==================== Approval Flow Configuration ====================

@admin_bp.route('/approval-flows', methods=['GET'])
@jwt_required()
@admin_required
def get_approval_flows():
    """Get approval flow configuration"""
    flows = ApprovalFlow.query.order_by(ApprovalFlow.level).all()
    return jsonify({'code': 200, 'message': 'Success', 'data': [f.to_dict() for f in flows]})


@admin_bp.route('/approval-flows', methods=['POST'])
@jwt_required()
@super_admin_required
def create_approval_flow():
    """Create approval flow node"""
    data = request.get_json()
    for field in ['level', 'level_name', 'required_role']:
        if field not in data:
            return jsonify({'code': 400, 'message': f'{field} is required'}), 400

    if ApprovalFlow.query.filter_by(level=data['level']).first():
        return jsonify({'code': 400, 'message': 'Level already exists'}), 400

    flow = ApprovalFlow(
        level=data['level'],
        level_name=data['level_name'],
        next_level=data.get('next_level'),
        reject_level=data.get('reject_level', 0),
        required_role=data['required_role'],
        description=data.get('description')
    )
    db.session.add(flow)
    db.session.commit()
    return jsonify({'code': 200, 'message': 'Created successfully', 'data': flow.to_dict()})


@admin_bp.route('/approval-flows/<int:flow_id>', methods=['PUT'])
@jwt_required()
@super_admin_required
def update_approval_flow(flow_id):
    """
    Update approval flow (core of dynamic configuration).
    Example: change next_level from 10 to 20 to skip department approval.
    """
    flow = ApprovalFlow.query.get(flow_id)
    if not flow:
        return jsonify({'code': 404, 'message': 'Approval flow not found'}), 404

    data = request.get_json()
    for field in ['level_name', 'next_level', 'reject_level', 'required_role', 'description', 'is_active']:
        if field in data:
            setattr(flow, field, data[field])

    db.session.commit()
    return jsonify({'code': 200, 'message': 'Updated successfully', 'data': flow.to_dict()})


# ==================== Role-Specific Dashboard ====================

@admin_bp.route('/dashboard', methods=['GET'])
@jwt_required()
def get_dashboard():
    """
    Role-differentiated dashboard.
    Returns different statistics based on the current user role:
      employee      - personal request summary
      dept_manager  - department requests + pending approval
      warehouse     - inventory status + today transactions
      purchaser     - procurement plan status + low stock list
      admin/super   - global overview
    """
    try:
        from app.models import StockTransaction, Notification, ProcurementPlan
        from datetime import datetime, timedelta

        current_user_id = int(get_jwt_identity())
        user = User.query.get(current_user_id)
        if not user:
            return jsonify({'code': 404, 'message': 'User not found'}), 404

        role = role_str(user.role)

        # ---------- Employee ----------
        if role == 'employee':
            my_requests = ProcurementRequest.query.filter_by(requester_id=current_user_id)
            recent = my_requests.order_by(ProcurementRequest.created_at.desc()).limit(5).all()
            unread = Notification.query.filter_by(user_id=current_user_id, is_read=False).count()

            return jsonify({'code': 200, 'message': 'Success', 'data': {
                'role': role,
                'my_requests': {
                    'total': my_requests.count(),
                    'pending': my_requests.filter(ProcurementRequest.status.in_([0, 10, 20])).count(),
                    'in_fulfillment': my_requests.filter(
                        ProcurementRequest.status.in_([40, 50, 70])
                    ).count(),
                    'delivered': my_requests.filter(ProcurementRequest.status.in_([30, 90])).count(),
                    'rejected': my_requests.filter(ProcurementRequest.status == -1).count()
                },
                'recent_requests': [r.to_dict() for r in recent],
                'unread_notifications': unread
            }})

        # ---------- Department Manager ----------
        if role == 'dept_manager':
            dept_reqs = ProcurementRequest.query.filter_by(department_id=user.department_id)
            recent = dept_reqs.order_by(ProcurementRequest.created_at.desc()).limit(5).all()
            unread = Notification.query.filter_by(user_id=current_user_id, is_read=False).count()

            return jsonify({'code': 200, 'message': 'Success', 'data': {
                'role': role,
                'dept_requests': {
                    'total': dept_reqs.count(),
                    'completed': dept_reqs.filter(ProcurementRequest.status.in_([30, 90])).count(),
                    'pending_my_approval': dept_reqs.filter(ProcurementRequest.status == 10).count()
                },
                'recent_requests': [r.to_dict() for r in recent],
                'unread_notifications': unread
            }})

        # ---------- Warehouse ----------
        if role == 'warehouse':
            today = datetime.now().date()
            today_in = StockTransaction.query.filter(
                StockTransaction.transaction_type == 'in',
                db.func.date(StockTransaction.created_at) == today
            ).count()
            today_out = StockTransaction.query.filter(
                StockTransaction.transaction_type == 'out',
                db.func.date(StockTransaction.created_at) == today
            ).count()
            recent_transactions = StockTransaction.query.order_by(
                StockTransaction.created_at.desc()
            ).limit(8).all()
            low_stock_list = Supply.query.filter(
                Supply.is_active == True,
                Supply.stock_quantity <= Supply.min_stock_level
            ).order_by(Supply.stock_quantity.asc()).limit(5).all()

            return jsonify({'code': 200, 'message': 'Success', 'data': {
                'role': role,
                'inventory': {
                    'total_supplies': Supply.query.filter(Supply.is_active == True).count(),
                    'low_stock': Supply.query.filter(
                        Supply.is_active == True,
                        Supply.stock_quantity <= Supply.min_stock_level
                    ).count(),
                    'out_of_stock': Supply.query.filter(
                        Supply.is_active == True, Supply.stock_quantity == 0
                    ).count(),
                    'unresolved_alerts': StockAlert.query.filter_by(is_resolved=False).count()
                },
                'today_transactions': {'in': today_in, 'out': today_out},
                'recent_transactions': [t.to_dict() for t in recent_transactions],
                'low_stock_list': [s.to_dict() for s in low_stock_list],
                'pending_goods_receipt': ProcurementRequest.query.filter(
                    ProcurementRequest.status == 50
                ).count(),
                'pending_issue_to_dept': ProcurementRequest.query.filter(
                    ProcurementRequest.status == 70
                ).count(),
                'awaiting_warehouse_issue': ProcurementRequest.query.filter(
                    ProcurementRequest.status == 40
                ).count(),
            }})

        # ---------- Purchaser ----------
        if role == 'purchaser':
            plans = ProcurementPlan.query.filter_by(purchaser_id=current_user_id)
            low_stock_list = Supply.query.filter(
                Supply.is_active == True,
                Supply.stock_quantity <= Supply.min_stock_level
            ).order_by(Supply.stock_quantity.asc()).all()
            recent_plans = plans.order_by(ProcurementPlan.created_at.desc()).limit(5).all()

            return jsonify({'code': 200, 'message': 'Success', 'data': {
                'role': role,
                'plans': {
                    'draft': plans.filter_by(status='draft').count(),
                    'ordered': plans.filter_by(status='ordered').count(),
                    'partial': plans.filter_by(status='partial').count(),
                    'completed': plans.filter_by(status='completed').count()
                },
                'pending_approval_requests': ProcurementRequest.query.filter(
                    ProcurementRequest.status == 20
                ).count(),
                'awaiting_procurement': ProcurementRequest.query.filter(
                    ProcurementRequest.status == 50
                ).count(),
                'low_stock_count': len(low_stock_list),
                'low_stock_list': [s.to_dict() for s in low_stock_list[:5]],
                'recent_plans': [p.to_dict() for p in recent_plans]
            }})

        # ---------- Admin / Super Admin (global overview) ----------
        role_distribution = db.session.query(
            User.role, db.func.count(User.id)
        ).filter(User.is_active == True).group_by(User.role).all()

        _low_q = Supply.query.filter(
            Supply.is_active == True,
            Supply.stock_quantity <= Supply.min_stock_level
        )
        _low_stock_count = _low_q.count()
        _low_stock_top = _low_q.order_by(Supply.stock_quantity.asc()).limit(10).all()

        recent_requests = ProcurementRequest.query.order_by(
            ProcurementRequest.created_at.desc()
        ).limit(8).all()
        recent_transactions = StockTransaction.query.order_by(
            StockTransaction.created_at.desc()
        ).limit(8).all()
        recent_notifications = Notification.query.order_by(
            Notification.created_at.desc()
        ).limit(10).all()

        return jsonify({'code': 200, 'message': 'Success', 'data': {
            'role': role,
            'users': {
                'total': User.query.filter(User.is_active == True).count(),
                'distribution': [{'role': r, 'count': c} for r, c in role_distribution]
            },
            'supplies': {
                'total': Supply.query.filter(Supply.is_active == True).count(),
                'low_stock': _low_stock_count
            },
            'low_stock_count': _low_stock_count,
            'low_stock_list': [s.to_dict() for s in _low_stock_top],
            'recent_requests': [r.to_dict() for r in recent_requests],
            'recent_transactions': [t.to_dict() for t in recent_transactions],
            'recent_notifications': [n.to_dict() for n in recent_notifications],
            'requests': {
                'pending': ProcurementRequest.query.filter(
                    ProcurementRequest.status.in_([0, 10, 20])
                ).count(),
                'completed': ProcurementRequest.query.filter(
                    ProcurementRequest.status.in_([30, 90])
                ).count(),
                'in_fulfillment': ProcurementRequest.query.filter(
                    ProcurementRequest.status.in_([40, 50, 70])
                ).count()
            },
            'alerts': {
                'unresolved': StockAlert.query.filter_by(is_resolved=False).count()
            },
            'categories': Category.query.count(),
            'suppliers': Supplier.query.filter(Supplier.is_active == True).count()
        }})
    except Exception as e:
        return jsonify({'code': 500, 'message': f'Dashboard failed: {str(e)}'}), 500


# ==================== Request Statistics ====================

@admin_bp.route('/request-statistics', methods=['GET'])
@jwt_required()
@admin_required
def get_request_statistics():
    """Procurement request statistics grouped by status"""
    from sqlalchemy import func

    stats = db.session.query(
        ProcurementRequest.status,
        func.count(ProcurementRequest.id).label('count'),
        func.sum(ProcurementRequest.total_amount).label('total_amount')
    ).group_by(ProcurementRequest.status).all()

    result = [{
        'status': stat.status,
        'status_name': ProcurementRequest.STATUS_MAP.get(stat.status, 'Unknown'),
        'count': stat.count,
        'total_amount': float(stat.total_amount or 0)
    } for stat in stats]

    return jsonify({'code': 200, 'message': 'Success', 'data': result})


# ==================== Supplier Product Requests (Listing Workflow) ====================

@admin_bp.route('/supplier-product-requests', methods=['GET'])
@jwt_required()
@admin_required
def list_supplier_product_requests():
    """List supplier-submitted product requests (admin)."""
    status = request.args.get('status')  # pending/approved/rejected
    query = SupplierProductRequest.query
    if status in ('pending', 'approved', 'rejected'):
        query = query.filter(SupplierProductRequest.status == status)
    reqs = query.order_by(SupplierProductRequest.created_at.desc()).all()
    return jsonify({'code': 200, 'message': 'Success', 'data': [r.to_dict() for r in reqs]})


@admin_bp.route('/supplier-product-requests/<int:req_id>/approve', methods=['POST'])
@jwt_required()
@admin_required
def approve_supplier_product_request(req_id):
    """Approve a supplier product request: create Supply and supplier quote."""
    req = SupplierProductRequest.query.get(req_id)
    if not req:
        return jsonify({'code': 404, 'message': 'Request not found'}), 404
    if req.status != 'pending':
        return jsonify({'code': 400, 'message': 'Request already processed'}), 400

    data = request.get_json() or {}
    admin_comment = data.get('admin_comment')

    # Create Supply (master item). This is internal catalog item.
    supply = Supply(
        name=req.name,
        category_id=req.category_id,
        supplier_id=req.supplier_id,  # legacy default supplier
        unit=req.unit,
        unit_price=req.unit_price,    # legacy default price
        image_url=req.image_url,
        stock_quantity=0,
        min_stock_level=10,
        max_stock_level=1000,
        lead_time_days=7,
        description=req.description
    )
    db.session.add(supply)
    db.session.flush()

    # Create supplier quote (supplier-specific)
    q = SupplyQuote.query.filter_by(supply_id=supply.id, supplier_id=req.supplier_id).first()
    if not q:
        q = SupplyQuote(
            supply_id=supply.id,
            supplier_id=req.supplier_id,
            unit_price=req.unit_price,
            image_url=req.image_url,
            is_active=True
        )
        db.session.add(q)
    else:
        q.unit_price = req.unit_price
        q.image_url = req.image_url
        q.is_active = True

    req.status = 'approved'
    req.admin_comment = admin_comment
    db.session.commit()
    return jsonify({'code': 200, 'message': 'Approved', 'data': {'request': req.to_dict(), 'supply': supply.to_dict(), 'quote': q.to_dict()}})


@admin_bp.route('/supplier-product-requests/<int:req_id>/reject', methods=['POST'])
@jwt_required()
@admin_required
def reject_supplier_product_request(req_id):
    """Reject a supplier product request (admin)."""
    req = SupplierProductRequest.query.get(req_id)
    if not req:
        return jsonify({'code': 404, 'message': 'Request not found'}), 404
    if req.status != 'pending':
        return jsonify({'code': 400, 'message': 'Request already processed'}), 400
    data = request.get_json() or {}
    admin_comment = (data.get('admin_comment') or '').strip()
    if not admin_comment:
        return jsonify({'code': 400, 'message': 'admin_comment is required'}), 400
    req.status = 'rejected'
    req.admin_comment = admin_comment
    db.session.commit()
    return jsonify({'code': 200, 'message': 'Rejected', 'data': req.to_dict()})


# ==================== Product feedback (admin overview) ====================

@admin_bp.route('/supply-feedback', methods=['GET'])
@jwt_required()
@admin_required
def list_all_supply_feedback():
    """Paginated list of all supply feedback; optional supply_id or keyword (supply name)."""
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 20, type=int), 100)
    supply_id = request.args.get('supply_id', type=int)
    keyword = (request.args.get('keyword') or '').strip()

    q = SupplyFeedback.query.join(Supply, SupplyFeedback.supply_id == Supply.id)
    if supply_id:
        q = q.filter(SupplyFeedback.supply_id == supply_id)
    if keyword:
        q = q.filter(Supply.name.like(f'%{keyword}%'))

    q = q.order_by(SupplyFeedback.created_at.desc())
    pagination = q.paginate(page=page, per_page=per_page, error_out=False)

    return jsonify({
        'code': 200,
        'message': 'Success',
        'data': {
            'list': [f.to_dict() for f in pagination.items],
            'total': pagination.total,
            'page': page,
            'pages': pagination.pages,
        },
    })


# ==================== Audit logs ====================

@admin_bp.route('/audit-logs', methods=['GET'])
@jwt_required()
@admin_required
def list_audit_logs():
    """Paginated audit logs; filter by keyword/action/entity_type."""
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 20, type=int), 100)
    keyword = (request.args.get('keyword') or '').strip()
    action = (request.args.get('action') or '').strip()
    entity_type = (request.args.get('entity_type') or '').strip()

    q = AuditLog.query
    if action:
        q = q.filter(AuditLog.action == action)
    if entity_type:
        q = q.filter(AuditLog.entity_type == entity_type)
    if keyword:
        q = q.filter(
            db.or_(
                AuditLog.action.like(f'%{keyword}%'),
                AuditLog.entity_type.like(f'%{keyword}%'),
                AuditLog.detail_json.like(f'%{keyword}%'),
            )
        )
    q = q.order_by(AuditLog.created_at.desc())
    pagination = q.paginate(page=page, per_page=per_page, error_out=False)
    return jsonify({
        'code': 200,
        'message': 'Success',
        'data': {
            'list': [x.to_dict() for x in pagination.items],
            'total': pagination.total,
            'page': page,
            'pages': pagination.pages,
        }
    })