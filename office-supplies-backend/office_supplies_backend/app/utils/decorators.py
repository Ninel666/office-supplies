"""
Permission Decorators
"""
from functools import wraps
from flask import jsonify
from flask_jwt_extended import get_jwt_identity
from app.models import User
from app.utils.roles import role_str


def admin_required(fn):
    """Requires admin or super_admin role"""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        current_user_id = get_jwt_identity()
        user = User.query.get(int(current_user_id))
        if not user:
            return jsonify({'code': 401, 'message': 'User not found'}), 401
        if role_str(user.role) not in ('admin', 'super_admin'):
            return jsonify({'code': 403, 'message': 'Admin permission required'}), 403
        return fn(*args, **kwargs)
    return wrapper


def super_admin_required(fn):
    """Requires super_admin role"""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        current_user_id = get_jwt_identity()
        user = User.query.get(int(current_user_id))
        if not user:
            return jsonify({'code': 401, 'message': 'User not found'}), 401
        if role_str(user.role) != 'super_admin':
            return jsonify({'code': 403, 'message': 'Super admin permission required'}), 403
        return fn(*args, **kwargs)
    return wrapper


def dept_manager_required(fn):
    """Requires dept_manager role or above"""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        current_user_id = get_jwt_identity()
        user = User.query.get(int(current_user_id))
        if not user:
            return jsonify({'code': 401, 'message': 'User not found'}), 401
        if role_str(user.role) not in ('dept_manager', 'admin', 'super_admin'):
            return jsonify({'code': 403, 'message': 'Manager permission required'}), 403
        return fn(*args, **kwargs)
    return wrapper


def warehouse_required(fn):
    """Requires warehouse role or above"""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        current_user_id = get_jwt_identity()
        user = User.query.get(int(current_user_id))
        if not user:
            return jsonify({'code': 401, 'message': 'User not found'}), 401
        if role_str(user.role) not in ('warehouse', 'admin', 'super_admin'):
            return jsonify({'code': 403, 'message': 'Warehouse permission required'}), 403
        return fn(*args, **kwargs)
    return wrapper


def purchaser_required(fn):
    """Requires purchaser role or above"""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        current_user_id = get_jwt_identity()
        user = User.query.get(int(current_user_id))
        if not user:
            return jsonify({'code': 401, 'message': 'User not found'}), 401
        if role_str(user.role) not in ('purchaser', 'admin', 'super_admin'):
            return jsonify({'code': 403, 'message': 'Purchaser permission required'}), 403
        return fn(*args, **kwargs)
    return wrapper


def roles_required(*roles):
    """Generic decorator: allows specified roles. Usage: @roles_required('warehouse', 'purchaser')"""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            current_user_id = get_jwt_identity()
            user = User.query.get(int(current_user_id))
            if not user:
                return jsonify({'code': 401, 'message': 'User not found'}), 401
            r = role_str(user.role)
            if r not in roles and r not in ('admin', 'super_admin'):
                return jsonify({'code': 403, 'message': 'Permission denied'}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator