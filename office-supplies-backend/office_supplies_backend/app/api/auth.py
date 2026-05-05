"""
Authentication API - Login, Register, Token Refresh, Password Reset
"""
import secrets
from flask import request, jsonify, current_app
from flask_jwt_extended import (
    create_access_token, create_refresh_token,
    jwt_required, get_jwt_identity
)
from app.api import auth_bp
from app.models import User, Supplier
from app import db, redis_client

PWD_RESET_REDIS_PREFIX = 'pwd_reset:'


@auth_bp.route('/forgot-password', methods=['POST'])
def forgot_password():
    """
    Request a password reset token for the given email.
    Token is stored in Redis (TTL from config). In development, token may be returned in JSON;
    in production, integrate email and set EXPOSE_PASSWORD_RESET_TOKEN=false.
    """
    data = request.get_json() or {}
    email = (data.get('email') or '').strip()
    if not email:
        return jsonify({'code': 400, 'message': 'Email is required'}), 400
    if '@' not in email or len(email) < 5:
        return jsonify({'code': 400, 'message': 'Invalid email format'}), 400

    if redis_client is None:
        return jsonify({'code': 503, 'message': 'Password reset is temporarily unavailable'}), 503

    user = User.query.filter(db.func.lower(User.email) == email.lower()).first()
    generic_msg = (
        'If an account exists for this email, follow the instructions to reset your password.'
    )

    if not user or not user.is_active:
        return jsonify({'code': 200, 'message': generic_msg, 'data': {}})

    token = secrets.token_urlsafe(32)
    ttl = current_app.config.get('PASSWORD_RESET_TOKEN_TTL', 3600)
    key = f'{PWD_RESET_REDIS_PREFIX}{token}'
    try:
        redis_client.setex(key, ttl, str(user.id))
    except Exception:
        return jsonify({'code': 503, 'message': 'Password reset is temporarily unavailable'}), 503

    data_out = {'expires_in': ttl}
    if current_app.config.get('EXPOSE_PASSWORD_RESET_TOKEN'):
        data_out['reset_token'] = token

    detail = (
        'Reset token issued. In production it would be emailed. '
        'Use the reset page before it expires.'
    )
    return jsonify({'code': 200, 'message': detail, 'data': data_out})


@auth_bp.route('/reset-password', methods=['POST'])
def reset_password():
    """Set a new password using a one-time token from forgot-password."""
    data = request.get_json() or {}
    token = (data.get('token') or '').strip()
    new_password = data.get('new_password') or ''

    if not token or not new_password:
        return jsonify({'code': 400, 'message': 'Token and new password are required'}), 400
    if len(new_password) < 6:
        return jsonify({'code': 400, 'message': 'Password must be at least 6 characters'}), 400

    if redis_client is None:
        return jsonify({'code': 503, 'message': 'Password reset is temporarily unavailable'}), 503

    key = f'{PWD_RESET_REDIS_PREFIX}{token}'
    try:
        raw = redis_client.get(key)
    except Exception:
        return jsonify({'code': 503, 'message': 'Password reset is temporarily unavailable'}), 503

    if not raw:
        return jsonify({
            'code': 400,
            'message': 'Invalid or expired reset link. Please request a new one.',
        }), 400

    user_id = int(raw.decode() if isinstance(raw, bytes) else raw)
    user = User.query.get(user_id)
    if not user:
        try:
            redis_client.delete(key)
        except Exception:
            pass
        return jsonify({'code': 400, 'message': 'Invalid reset link.'}), 400

    user.set_password(new_password)
    db.session.commit()
    try:
        redis_client.delete(key)
    except Exception:
        pass

    return jsonify({'code': 200, 'message': 'Password reset successful. You can log in now.'})


@auth_bp.route('/login', methods=['POST'])
def login():
    """User login"""
    data = request.get_json()
    
    if not data:
        return jsonify({'code': 400, 'message': 'Request body is empty'}), 400
    
    username = (data.get('username') or '').strip()
    # Be tolerant to accidental whitespace from copy/paste in demo.
    password = (data.get('password') or '').strip()
    
    if not username or not password:
        return jsonify({'code': 400, 'message': 'Username and password are required'}), 400
    
    # Be tolerant to whitespace/case. Also allow login via email for convenience.
    if '@' in username:
        user = User.query.filter(db.func.lower(User.email) == username.lower()).first()
    else:
        user = User.query.filter(db.func.lower(db.func.trim(User.username)) == username.lower()).first()
    
    if not user or not user.check_password(password):
        return jsonify({'code': 401, 'message': 'Invalid username or password'}), 401
    
    if not user.is_active:
        return jsonify({'code': 403, 'message': 'Account is disabled'}), 403

    access_token = create_access_token(identity=str(user.id))
    refresh_token = create_refresh_token(identity=str(user.id))
    
    return jsonify({
        'code': 200,
        'message': 'Login successful',
        'data': {
            'access_token': access_token,
            'refresh_token': refresh_token,
            'user': user.to_dict()
        }
    })


@auth_bp.route('/register', methods=['POST'])
def register():
    """User registration"""
    data = request.get_json()
    
    if not data:
        return jsonify({'code': 400, 'message': 'Request body is empty'}), 400

    allowed_roles = ['employee', 'dept_manager', 'warehouse', 'purchaser', 'supplier', 'admin', 'super_admin']
    role = data.get('role', 'employee')
    if role not in allowed_roles:
        return jsonify({'code': 400, 'message': 'Invalid role'}), 400
    
    required_fields = ['username', 'password', 'email', 'real_name']
    for field in required_fields:
        if not data.get(field):
            return jsonify({'code': 400, 'message': f'{field} is required'}), 400

    # Normalize common fields to avoid leading/trailing whitespace issues.
    data['username'] = (data.get('username') or '').strip()
    data['email'] = (data.get('email') or '').strip()
    data['real_name'] = (data.get('real_name') or '').strip()
    
    if User.query.filter(db.func.trim(User.username) == data['username']).first():
        return jsonify({'code': 400, 'message': 'Username already exists'}), 400
    
    if User.query.filter(db.func.lower(User.email) == data['email'].lower()).first():
        return jsonify({'code': 400, 'message': 'Email already registered'}), 400
    
    try:
        if role == 'dept_manager' and not data.get('department_id'):
            return jsonify({'code': 400, 'message': 'department_id is required for dept_manager'}), 400

        if role == 'supplier':
            supplier_id = data.get('supplier_id')
            supplier_company_name = (data.get('supplier_company_name') or '').strip()
            invite_code = (data.get('invite_code') or '').strip()
            # New flow: supplier registers with a company name; system will create or reuse Supplier.
            if not supplier_company_name and not supplier_id:
                return jsonify({'code': 400, 'message': 'supplier_company_name is required for supplier'}), 400
            if not invite_code:
                return jsonify({'code': 400, 'message': 'invite_code is required for supplier registration'}), 400
            if invite_code != current_app.config.get('SUPPLIER_INVITE_CODE'):
                return jsonify({'code': 403, 'message': 'Invalid supplier invite code'}), 403
            if supplier_company_name:
                sup = Supplier.query.filter(
                    db.func.lower(Supplier.name) == supplier_company_name.lower(),
                    Supplier.is_active == True
                ).first()
            else:
                sup = Supplier.query.get(supplier_id)
                if not sup or not sup.is_active:
                    return jsonify({'code': 400, 'message': 'Supplier company not found'}), 400

        user = User(
            username=data['username'],
            email=data['email'],
            real_name=data['real_name'],
            phone=data.get('phone'),
            department_id=data.get('department_id'),
            role=role,
            supplier_id=None
        )
        user.set_password(data['password'])
        
        db.session.add(user)
        db.session.flush()

        if role == 'supplier':
            # Create supplier company if needed, then bind the account to it.
            if not sup:
                sup = Supplier(
                    name=supplier_company_name,
                    is_active=True,
                    created_by_id=int(user.id),
                )
                db.session.add(sup)
                db.session.flush()
            user.supplier_id = int(sup.id)
            # Backfill created_by_id for legacy existing suppliers with NULL.
            if sup.created_by_id is None:
                sup.created_by_id = int(user.id)

        db.session.commit()
        
        return jsonify({
            'code': 200,
            'message': 'Registration successful',
            'data': user.to_dict()
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'Registration failed: {str(e)}'}), 500


@auth_bp.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    """Refresh access token"""
    current_user_id = get_jwt_identity()
    access_token = create_access_token(identity=current_user_id)
    
    return jsonify({
        'code': 200,
        'message': 'Token refreshed',
        'data': {'access_token': access_token}
    })


@auth_bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    """Get current user profile"""
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)
    
    if not user:
        return jsonify({'code': 404, 'message': 'User not found'}), 404
    
    return jsonify({
        'code': 200,
        'message': 'Success',
        'data': user.to_dict()
    })


@auth_bp.route('/password', methods=['PUT'])
@jwt_required()
def change_password():
    """Change password"""
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)
    
    data = request.get_json()
    old_password = data.get('old_password')
    new_password = data.get('new_password')
    
    if not old_password or not new_password:
        return jsonify({'code': 400, 'message': 'Old password and new password are required'}), 400
    
    if not user.check_password(old_password):
        return jsonify({'code': 400, 'message': 'Old password is incorrect'}), 400
    
    user.set_password(new_password)
    db.session.commit()
    
    return jsonify({'code': 200, 'message': 'Password changed successfully'})

@auth_bp.route('/departments', methods=['GET'])
def get_public_departments():
    """Get departments for registration (public)"""
    from app.models import Department
    departments = Department.query.all()
    return jsonify({
        'code': 200,
        'message': 'Success',
        'data': [d.to_dict() for d in departments]
    })


@auth_bp.route('/suppliers', methods=['GET'])
def get_public_suppliers():
    """Get suppliers for supplier registration (public)."""
    suppliers = Supplier.query.filter_by(is_active=True).order_by(Supplier.name.asc()).all()
    return jsonify({
        'code': 200,
        'message': 'Success',
        'data': [s.to_dict() for s in suppliers]
    })