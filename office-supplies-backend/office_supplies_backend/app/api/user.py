"""
User Management API
"""
from flask import request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.api import user_bp
from app.models import User, Supplier
from app import db
from app.utils.decorators import admin_required


@user_bp.route('/list', methods=['GET'])
@jwt_required()
@admin_required
def get_users():
    """Get user list (admin only)"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    keyword = request.args.get('keyword', '')
    department_id = request.args.get('department_id', type=int)
    role = request.args.get('role')
    
    query = User.query
    
    if keyword:
        query = query.filter(
            db.or_(
                User.username.like(f'%{keyword}%'),
                User.real_name.like(f'%{keyword}%'),
                User.email.like(f'%{keyword}%')
            )
        )
    
    if department_id:
        query = query.filter(User.department_id == department_id)
    
    if role:
        query = query.filter(User.role == role)
    
    pagination = query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return jsonify({
        'code': 200,
        'message': 'Success',
        'data': {
            'list': [u.to_dict() for u in pagination.items],
            'total': pagination.total,
            'page': page,
            'per_page': per_page,
            'pages': pagination.pages
        }
    })


@user_bp.route('/<int:user_id>', methods=['GET'])
@jwt_required()
def get_user(user_id):
    """Get single user info"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({'code': 404, 'message': 'User not found'}), 404
    
    return jsonify({
        'code': 200,
        'message': 'Success',
        'data': user.to_dict()
    })


@user_bp.route('/<int:user_id>', methods=['PUT'])
@jwt_required()
@admin_required
def update_user(user_id):
    """Update user info (admin only)"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({'code': 404, 'message': 'User not found'}), 404
    
    data = request.get_json()
    
    if 'real_name' in data:
        user.real_name = data['real_name']
    if 'phone' in data:
        user.phone = data['phone']
    if 'department_id' in data:
        user.department_id = data['department_id']
    if 'role' in data:
        user.role = data['role']
    if 'supplier_id' in data:
        # Only meaningful when role == 'supplier'. Admin can link/unlink.
        sid = data.get('supplier_id')
        if sid:
            sup = Supplier.query.get(sid)
            if not sup:
                return jsonify({'code': 404, 'message': 'Supplier not found'}), 404
            user.supplier_id = sid
        else:
            user.supplier_id = None
    if 'is_active' in data:
        user.is_active = data['is_active']
    
    try:
        db.session.commit()
        return jsonify({
            'code': 200,
            'message': 'Updated successfully',
            'data': user.to_dict()
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'Update failed: {str(e)}'}), 500


@user_bp.route('/<int:user_id>', methods=['DELETE'])
@jwt_required()
@admin_required
def delete_user(user_id):
    """Delete user (admin only)"""
    current_user_id = get_jwt_identity()
    
    if current_user_id == user_id:
        return jsonify({'code': 400, 'message': 'Cannot delete yourself'}), 400
    
    user = User.query.get(user_id)
    if not user:
        return jsonify({'code': 404, 'message': 'User not found'}), 404
    
    try:
        db.session.delete(user)
        db.session.commit()
        return jsonify({'code': 200, 'message': 'Deleted successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'Delete failed: {str(e)}'}), 500


@user_bp.route('/<int:user_id>/reset-password', methods=['POST'])
@jwt_required()
@admin_required
def reset_password(user_id):
    """Reset user password (admin only)"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({'code': 404, 'message': 'User not found'}), 404
    
    data = request.get_json()
    new_password = data.get('new_password', '123456')
    
    user.set_password(new_password)
    db.session.commit()
    
    return jsonify({'code': 200, 'message': 'Password reset successfully'})
