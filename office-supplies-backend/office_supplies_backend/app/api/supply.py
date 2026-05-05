"""
Office Supplies API - Supplies, Categories, Suppliers
"""
from datetime import datetime
from flask import request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.api import supply_bp
from app.models import Supply, Category, Supplier, User, SupplyQuote, SupplierProductRequest, SupplyFeedback, SupplierCategory
from app import db
from app.utils.decorators import admin_required, roles_required, warehouse_required
from app.utils.roles import role_str
from app.utils.audit import audit_log


def _internal_catalog_user():
    """Suppliers use Supplier Portal; catalog feedback is for internal staff."""
    uid = int(get_jwt_identity())
    user = User.query.get(uid)
    if not user:
        return None, (jsonify({'code': 401, 'message': 'User not found'}), 401)
    if role_str(user.role) == 'supplier':
        return None, (jsonify({'code': 403, 'message': 'Product feedback is for internal users'}), 403)
    return user, None


def _supplier_user():
    uid = int(get_jwt_identity())
    user = User.query.get(uid)
    if not user:
        return None, (jsonify({'code': 401, 'message': 'User not found'}), 401)
    if role_str(user.role) != 'supplier':
        return None, (jsonify({'code': 403, 'message': 'Supplier permission required'}), 403)
    if not user.supplier_id:
        return None, (jsonify({'code': 400, 'message': 'Supplier account is not linked to a supplier company'}), 400)
    return user, None


# ==================== Categories ====================

@supply_bp.route('/categories', methods=['GET'])
@jwt_required()
def get_categories():
    """Get all categories"""
    categories = Category.query.all()
    return jsonify({
        'code': 200,
        'message': 'Success',
        'data': [c.to_dict() for c in categories]
    })


@supply_bp.route('/categories', methods=['POST'])
@jwt_required()
@admin_required
def create_category():
    """Create category"""
    data = request.get_json()
    
    if not data.get('name'):
        return jsonify({'code': 400, 'message': 'Category name is required'}), 400
    
    if Category.query.filter_by(name=data['name']).first():
        return jsonify({'code': 400, 'message': 'Category already exists'}), 400
    
    category = Category(
        name=data['name'],
        description=data.get('description')
    )
    
    db.session.add(category)
    db.session.commit()
    
    return jsonify({
        'code': 200,
        'message': 'Created successfully',
        'data': category.to_dict()
    })


# ==================== Suppliers ====================

@supply_bp.route('/supplier-categories', methods=['GET'])
@jwt_required()
def list_supplier_categories():
    """List supplier categories. Internal users see all; suppliers can also read for display."""
    rows = SupplierCategory.query.order_by(SupplierCategory.name.asc()).all()
    return jsonify({'code': 200, 'message': 'Success', 'data': [c.to_dict() for c in rows]})


@supply_bp.route('/supplier-categories', methods=['POST'])
@jwt_required()
@admin_required
def create_supplier_category():
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({'code': 400, 'message': 'name is required'}), 400
    if SupplierCategory.query.filter(db.func.lower(SupplierCategory.name) == name.lower()).first():
        return jsonify({'code': 400, 'message': 'Category already exists'}), 400
    c = SupplierCategory(
        name=name,
        description=(data.get('description') or '').strip() or None,
        is_active=bool(data.get('is_active', True)),
    )
    db.session.add(c)
    db.session.commit()
    audit_log('supplier_category.created', 'supplier_category', c.id, {'name': c.name})
    return jsonify({'code': 200, 'message': 'Created', 'data': c.to_dict()})


@supply_bp.route('/supplier-categories/<int:category_id>', methods=['PUT'])
@jwt_required()
@admin_required
def update_supplier_category(category_id):
    c = SupplierCategory.query.get(category_id)
    if not c:
        return jsonify({'code': 404, 'message': 'Category not found'}), 404
    data = request.get_json() or {}
    if 'name' in data:
        name = (data.get('name') or '').strip()
        if not name:
            return jsonify({'code': 400, 'message': 'name is required'}), 400
        dup = SupplierCategory.query.filter(
            db.func.lower(SupplierCategory.name) == name.lower(),
            SupplierCategory.id != c.id
        ).first()
        if dup:
            return jsonify({'code': 400, 'message': 'Category name already exists'}), 400
        c.name = name
    if 'description' in data:
        c.description = (data.get('description') or '').strip() or None
    if 'is_active' in data:
        c.is_active = bool(data.get('is_active'))
    db.session.commit()
    audit_log('supplier_category.updated', 'supplier_category', c.id, {'name': c.name, 'is_active': c.is_active})
    return jsonify({'code': 200, 'message': 'Updated', 'data': c.to_dict()})


@supply_bp.route('/suppliers', methods=['GET'])
@jwt_required()
def get_suppliers():
    """Get supplier list.

    Admin / super_admin / warehouse: all active suppliers (catalog + dropdowns).
    Purchaser and other roles: only suppliers created by the current user.
    Legacy rows with created_by_id NULL are visible to admin/warehouse only.
    """
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    keyword = request.args.get('keyword', '')

    uid = int(get_jwt_identity())
    user = User.query.get(uid)
    if not user:
        return jsonify({'code': 401, 'message': 'User not found'}), 401
    category_id = request.args.get('category_id', type=int)
    query = Supplier.query.filter(Supplier.is_active == True)
    # Purchasers need full supplier visibility to compare quotes and place orders.
    if role_str(user.role) not in ('super_admin', 'admin', 'warehouse', 'purchaser'):
        query = query.filter(Supplier.created_by_id == uid)
    
    if keyword:
        query = query.filter(
            db.or_(
                Supplier.name.like(f'%{keyword}%'),
                Supplier.contact_person.like(f'%{keyword}%')
            )
        )

    if category_id:
        query = query.filter(Supplier.category_id == category_id)
    
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    
    return jsonify({
        'code': 200,
        'message': 'Success',
        'data': {
            'list': [s.to_dict() for s in pagination.items],
            'total': pagination.total,
            'page': page,
            'pages': pagination.pages
        }
    })


@supply_bp.route('/suppliers', methods=['POST'])
@jwt_required()
@roles_required('purchaser')
def create_supplier():
    """Create supplier (purchaser or admin/super_admin)."""
    data = request.get_json()
    
    if not data.get('name'):
        return jsonify({'code': 400, 'message': 'Supplier name is required'}), 400
    
    uid = int(get_jwt_identity())
    supplier = Supplier(
        name=data['name'],
        contact_person=data.get('contact_person'),
        phone=data.get('phone'),
        email=data.get('email'),
        address=data.get('address'),
        category_id=data.get('category_id'),
        created_by_id=uid
    )
    
    db.session.add(supplier)
    db.session.commit()
    audit_log('supplier.created', 'supplier', supplier.id, {'name': supplier.name, 'category_id': supplier.category_id})
    
    return jsonify({
        'code': 200,
        'message': 'Created successfully',
        'data': supplier.to_dict()
    })


@supply_bp.route('/suppliers/<int:supplier_id>', methods=['PUT'])
@jwt_required()
@roles_required('purchaser')
def update_supplier(supplier_id):
    """Update supplier. Purchaser may only update suppliers they created."""
    uid = int(get_jwt_identity())
    user = User.query.get(uid)
    supplier = Supplier.query.get(supplier_id)
    if not supplier:
        return jsonify({'code': 404, 'message': 'Supplier not found'}), 404
    if user and role_str(user.role) == 'purchaser' and supplier.created_by_id != uid:
        return jsonify({'code': 403, 'message': 'You can only edit suppliers you created'}), 403

    data = request.get_json()
    
    for field in ['name', 'contact_person', 'phone', 'email', 'address', 'is_active', 'category_id']:
        if field in data:
            setattr(supplier, field, data[field])
    
    db.session.commit()
    audit_log('supplier.updated', 'supplier', supplier.id, {'name': supplier.name, 'category_id': supplier.category_id, 'is_active': supplier.is_active})
    
    return jsonify({
        'code': 200,
        'message': 'Updated successfully',
        'data': supplier.to_dict()
    })


@supply_bp.route('/supplier/payment-qr', methods=['GET'])
@jwt_required()
@roles_required('supplier')
def supplier_get_payment_qr():
    """Supplier portal: get my company payment QR image URL."""
    uid = int(get_jwt_identity())
    user = User.query.get(uid)
    if not user or role_str(user.role) != 'supplier':
        return jsonify({'code': 403, 'message': 'Supplier permission required'}), 403
    if not user.supplier_id:
        return jsonify({'code': 400, 'message': 'Supplier account is not linked to a supplier company'}), 400
    sup = Supplier.query.get(int(user.supplier_id))
    if not sup:
        return jsonify({'code': 404, 'message': 'Supplier company not found'}), 404
    return jsonify({'code': 200, 'message': 'Success', 'data': {'payment_qr_url': sup.payment_qr_url}})


@supply_bp.route('/supplier/payment-qr', methods=['POST'])
@jwt_required()
@roles_required('supplier')
def supplier_set_payment_qr():
    """Supplier portal: set my company payment QR image URL. Body: {payment_qr_url}"""
    uid = int(get_jwt_identity())
    user = User.query.get(uid)
    if not user or role_str(user.role) != 'supplier':
        return jsonify({'code': 403, 'message': 'Supplier permission required'}), 403
    if not user.supplier_id:
        return jsonify({'code': 400, 'message': 'Supplier account is not linked to a supplier company'}), 400
    sup = Supplier.query.get(int(user.supplier_id))
    if not sup:
        return jsonify({'code': 404, 'message': 'Supplier company not found'}), 404
    data = request.get_json() or {}
    url = (data.get('payment_qr_url') or '').strip()
    if not url:
        return jsonify({'code': 400, 'message': 'payment_qr_url is required'}), 400
    sup.payment_qr_url = url
    db.session.commit()
    audit_log('supplier.payment_qr_set', 'supplier', sup.id, {'supplier_name': sup.name})
    return jsonify({'code': 200, 'message': 'Saved', 'data': {'payment_qr_url': sup.payment_qr_url}})


@supply_bp.route('/supplier/feedback', methods=['GET'])
@jwt_required()
@roles_required('supplier')
def supplier_list_feedback():
    """Supplier portal: list feedback related to this supplier's supplies/quotes."""
    user, err = _supplier_user()
    if err is not None:
        return err
    sid = int(user.supplier_id)

    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 20, type=int), 100)

    # Prefer direct supplier-linked feedback (created from receiving flow).
    q_direct = SupplyFeedback.query.filter(SupplyFeedback.supplier_id == sid).order_by(SupplyFeedback.created_at.desc())
    pagination_direct = q_direct.paginate(page=page, per_page=per_page, error_out=False)
    if pagination_direct.total > 0:
        return jsonify({
            'code': 200,
            'message': 'Success',
            'data': {
                'list': [fb.to_dict() for fb in pagination_direct.items],
                'total': pagination_direct.total,
                'page': page,
                'pages': pagination_direct.pages,
            }
        })

    # Supplies the supplier quoted (new model) + legacy supply.supplier_id.
    quoted_supply_ids = [
        r[0] for r in db.session.query(SupplyQuote.supply_id).filter(
            SupplyQuote.supplier_id == sid,
            SupplyQuote.is_active == True
        ).distinct().all()
    ]
    legacy_supply_ids = [
        r[0] for r in db.session.query(Supply.id).filter(Supply.supplier_id == sid).distinct().all()
    ]
    supply_ids = list({*quoted_supply_ids, *legacy_supply_ids})
    if not supply_ids:
        return jsonify({'code': 200, 'message': 'Success', 'data': {'list': [], 'total': 0, 'page': page, 'pages': 0}})
    q = SupplyFeedback.query.filter(SupplyFeedback.supply_id.in_(supply_ids)).order_by(SupplyFeedback.created_at.desc())
    pagination = q.paginate(page=page, per_page=per_page, error_out=False)
    return jsonify({
        'code': 200,
        'message': 'Success',
        'data': {
            'list': [fb.to_dict() for fb in pagination.items],
            'total': pagination.total,
            'page': page,
            'pages': pagination.pages,
        }
    })


# ==================== Supplies ====================

@supply_bp.route('/list', methods=['GET'])
@jwt_required()
def get_supplies():
    """Get supply list"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    keyword = request.args.get('keyword', '')
    category_id = request.args.get('category_id', type=int)
    supplier_id = request.args.get('supplier_id', type=int)
    # Never use type=bool on query strings: bool("false") is True in Python.
    _ls = request.args.get('low_stock')
    low_stock_only = (
        str(_ls).strip().lower() in ('1', 'true', 'yes', 'on')
        if _ls is not None
        else False
    )

    query = Supply.query.filter(Supply.is_active == True)
    
    if keyword:
        query = query.filter(Supply.name.like(f'%{keyword}%'))
    
    if category_id:
        query = query.filter(Supply.category_id == category_id)
    
    if supplier_id:
        query = query.filter(Supply.supplier_id == supplier_id)
    
    if low_stock_only:
        query = query.filter(Supply.stock_quantity <= Supply.min_stock_level)
    
    pagination = query.order_by(Supply.name).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return jsonify({
        'code': 200,
        'message': 'Success',
        'data': {
            'list': [s.to_dict() for s in pagination.items],
            'total': pagination.total,
            'page': page,
            'pages': pagination.pages
        }
    })


@supply_bp.route('/<int:supply_id>', methods=['GET'])
@jwt_required()
def get_supply(supply_id):
    """Get supply detail"""
    supply = Supply.query.get(supply_id)
    if not supply:
        return jsonify({'code': 404, 'message': 'Supply not found'}), 404
    
    return jsonify({
        'code': 200,
        'message': 'Success',
        'data': supply.to_dict()
    })


@supply_bp.route('/<int:supply_id>/quotes', methods=['GET'])
@jwt_required()
def get_supply_quotes(supply_id):
    """Get active supplier quotes for a supply item (sorted by unit price)."""
    supply = Supply.query.get(supply_id)
    if not supply:
        return jsonify({'code': 404, 'message': 'Supply not found'}), 404

    quotes = SupplyQuote.query.filter_by(supply_id=supply_id, is_active=True).order_by(
        SupplyQuote.unit_price.asc()
    ).all()

    # Backward compatibility: if no quotes exist, expose the legacy single supplier/price (if present).
    if not quotes and supply.supplier_id:
        return jsonify({
            'code': 200,
            'message': 'Success',
            'data': [{
                'supply_id': supply.id,
                'supplier_id': supply.supplier_id,
                'supplier_name': supply.supplier.name if supply.supplier else None,
                'unit_price': float(supply.unit_price),
                'is_active': True
            }]
        })

    return jsonify({'code': 200, 'message': 'Success', 'data': [q.to_dict() for q in quotes]})


@supply_bp.route('/<int:supply_id>/feedback', methods=['GET'])
@jwt_required()
def list_supply_feedback(supply_id):
    """List feedback for a supply (newest first). Internal users only."""
    _user, err_response = _internal_catalog_user()
    if err_response is not None:
        return err_response

    supply = Supply.query.get(supply_id)
    if not supply:
        return jsonify({'code': 404, 'message': 'Supply not found'}), 404

    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 20, type=int), 100)

    q = SupplyFeedback.query.filter_by(supply_id=supply_id).order_by(SupplyFeedback.created_at.desc())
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


@supply_bp.route('/<int:supply_id>/feedback', methods=['POST'])
@jwt_required()
def create_supply_feedback(supply_id):
    """Submit feedback for a supply. Body: { comment, rating? 1–5 }. Internal users only."""
    user, err_response = _internal_catalog_user()
    if err_response is not None:
        return err_response

    supply = Supply.query.get(supply_id)
    if not supply:
        return jsonify({'code': 404, 'message': 'Supply not found'}), 404

    data = request.get_json() or {}
    comment = (data.get('comment') or '').strip()
    if len(comment) < 3:
        return jsonify({'code': 400, 'message': 'comment is required (at least 3 characters)'}), 400
    if len(comment) > 4000:
        return jsonify({'code': 400, 'message': 'comment is too long'}), 400

    rating = data.get('rating')
    if rating is not None:
        try:
            rating = int(rating)
        except (TypeError, ValueError):
            return jsonify({'code': 400, 'message': 'rating must be an integer 1–5'}), 400
        if rating < 1 or rating > 5:
            return jsonify({'code': 400, 'message': 'rating must be between 1 and 5'}), 400

    damage_claimed = data.get('damage_quantity_claimed')
    damage_quantity_claimed = None
    if damage_claimed is not None:
        try:
            damage_quantity_claimed = int(damage_claimed)
        except (TypeError, ValueError):
            return jsonify({'code': 400, 'message': 'damage_quantity_claimed must be an integer'}), 400
        if damage_quantity_claimed < 0:
            return jsonify({'code': 400, 'message': 'damage_quantity_claimed cannot be negative'}), 400
        if damage_quantity_claimed == 0:
            damage_quantity_claimed = None

    supplier_id = data.get('supplier_id')
    purchase_order_id = data.get('purchase_order_id')

    fb = SupplyFeedback(
        supply_id=supply_id,
        user_id=user.id,
        comment=comment,
        rating=rating,
        damage_quantity_claimed=damage_quantity_claimed,
        supplier_id=int(supplier_id) if supplier_id else None,
        purchase_order_id=int(purchase_order_id) if purchase_order_id else None,
    )
    db.session.add(fb)
    db.session.commit()
    audit_log('supply_feedback.created', 'supply_feedback', fb.id, {'supply_id': fb.supply_id, 'supplier_id': fb.supplier_id, 'purchase_order_id': fb.purchase_order_id})
    return jsonify({'code': 200, 'message': 'Thank you', 'data': fb.to_dict()})


@supply_bp.route('/<int:supply_id>/feedback/<int:feedback_id>/deduct-damage', methods=['POST'])
@jwt_required()
@warehouse_required
def deduct_damage_from_feedback(supply_id, feedback_id):
    """
    Confirm damaged quantity against stock (one or more deductions until claimed amount is covered).
    Body: { "quantity": optional int; defaults to remaining claimed amount }
    If feedback has no damage_quantity_claimed, quantity is required.
    """
    from app.api.inventory import deduct_stock_with_lock

    uid = int(get_jwt_identity())
    fb = SupplyFeedback.query.get(feedback_id)
    if not fb or fb.supply_id != supply_id:
        return jsonify({'code': 404, 'message': 'Feedback not found'}), 404

    claimed = int(fb.damage_quantity_claimed or 0)
    deducted = int(fb.damage_quantity_deducted or 0)
    data = request.get_json() or {}
    req_qty = data.get('quantity')

    if claimed > 0:
        pending = claimed - deducted
        if pending <= 0:
            return jsonify({'code': 400, 'message': 'No pending damage quantity for this feedback'}), 400
        if req_qty is None:
            qty = pending
        else:
            try:
                qty = int(req_qty)
            except (TypeError, ValueError):
                return jsonify({'code': 400, 'message': 'quantity must be an integer'}), 400
        if qty <= 0:
            return jsonify({'code': 400, 'message': 'quantity must be positive'}), 400
        qty = min(qty, pending)
    else:
        if fb.damage_handled_at is not None:
            return jsonify({'code': 400, 'message': 'This feedback was already processed'}), 400
        if req_qty is None:
            return jsonify({
                'code': 400,
                'message': 'quantity is required when no damage_quantity_claimed was reported',
            }), 400
        try:
            qty = int(req_qty)
        except (TypeError, ValueError):
            return jsonify({'code': 400, 'message': 'quantity must be an integer'}), 400
        if qty <= 0:
            return jsonify({'code': 400, 'message': 'quantity must be positive'}), 400

    ok, msg = deduct_stock_with_lock(
        supply_id=supply_id,
        quantity=qty,
        operator_id=uid,
        reference_type='supply_feedback',
        reference_id=feedback_id,
        remarks='Damage deduction (product feedback)',
    )
    if not ok:
        return jsonify({'code': 400, 'message': msg}), 400

    fb.damage_quantity_deducted = deducted + qty
    if claimed > 0 and fb.damage_quantity_deducted >= claimed:
        fb.damage_handled_by_id = uid
        fb.damage_handled_at = datetime.utcnow()
    elif claimed == 0:
        fb.damage_handled_by_id = uid
        fb.damage_handled_at = datetime.utcnow()

    db.session.commit()
    return jsonify({'code': 200, 'message': msg, 'data': fb.to_dict()})


@supply_bp.route('/<int:supply_id>/quotes', methods=['POST'])
@jwt_required()
@admin_required
def upsert_supply_quote(supply_id):
    """Create or update a quote for a supply (admin). Body: {supplier_id, unit_price, is_active?}"""
    supply = Supply.query.get(supply_id)
    if not supply:
        return jsonify({'code': 404, 'message': 'Supply not found'}), 404

    data = request.get_json() or {}
    supplier_id = data.get('supplier_id')
    unit_price = data.get('unit_price')
    if not supplier_id or unit_price is None:
        return jsonify({'code': 400, 'message': 'supplier_id and unit_price are required'}), 400

    supplier = Supplier.query.get(supplier_id)
    if not supplier:
        return jsonify({'code': 404, 'message': 'Supplier not found'}), 404

    q = SupplyQuote.query.filter_by(supply_id=supply_id, supplier_id=supplier_id).first()
    if not q:
        q = SupplyQuote(supply_id=supply_id, supplier_id=supplier_id, unit_price=unit_price, image_url=data.get('image_url'))
        db.session.add(q)
    else:
        q.unit_price = unit_price
        if 'image_url' in data:
            q.image_url = data.get('image_url')
        if 'is_active' in data:
            q.is_active = bool(data['is_active'])

    db.session.commit()
    return jsonify({'code': 200, 'message': 'Saved', 'data': q.to_dict()})


@supply_bp.route('/supplier/my-quotes', methods=['GET'])
@jwt_required()
@roles_required('supplier')
def supplier_my_quotes():
    """Supplier portal: list supplies and this supplier's quote (if any)."""
    uid = int(get_jwt_identity())
    user = User.query.get(uid)
    if not user or role_str(user.role) != 'supplier':
        return jsonify({'code': 403, 'message': 'Supplier permission required'}), 403
    if not user.supplier_id:
        return jsonify({'code': 400, 'message': 'Supplier account is not linked to a supplier company'}), 400
    category_id = request.args.get('category_id', type=int)
    qsup = Supply.query.filter(Supply.is_active == True)
    if category_id:
        qsup = qsup.filter(Supply.category_id == category_id)
    supplies = qsup.order_by(Supply.name.asc()).all()
    # Build a map of existing quotes for this supplier
    quotes = SupplyQuote.query.filter_by(supplier_id=user.supplier_id).all()
    qmap = {q.supply_id: q for q in quotes}

    data = []
    for s in supplies:
        q = qmap.get(s.id)
        data.append({
            'supply_id': s.id,
            'supply_name': s.name,
            'unit': s.unit,
            'default_unit_price': float(s.unit_price),
            'quote': q.to_dict() if q else None
        })
    return jsonify({'code': 200, 'message': 'Success', 'data': data})


@supply_bp.route('/supplier/my-quotes', methods=['POST'])
@jwt_required()
@roles_required('supplier')
def supplier_upsert_my_quote():
    """Supplier portal: upsert my quote for a supply. Body: {supply_id, unit_price, image_url?, is_active?}"""
    uid = int(get_jwt_identity())
    user = User.query.get(uid)
    if not user or role_str(user.role) != 'supplier':
        return jsonify({'code': 403, 'message': 'Supplier permission required'}), 403
    if not user.supplier_id:
        return jsonify({'code': 400, 'message': 'Supplier account is not linked to a supplier company'}), 400

    data = request.get_json() or {}
    supply_id = data.get('supply_id')
    unit_price = data.get('unit_price')
    if not supply_id or unit_price is None:
        return jsonify({'code': 400, 'message': 'supply_id and unit_price are required'}), 400

    supply = Supply.query.get(supply_id)
    if not supply:
        return jsonify({'code': 404, 'message': 'Supply not found'}), 404

    q = SupplyQuote.query.filter_by(supply_id=supply_id, supplier_id=user.supplier_id).first()
    if not q:
        q = SupplyQuote(
            supply_id=supply_id,
            supplier_id=user.supplier_id,
            unit_price=unit_price,
            image_url=data.get('image_url'),
            is_active=bool(data['is_active']) if 'is_active' in data else True,
        )
        db.session.add(q)
    else:
        q.unit_price = unit_price
        if 'image_url' in data:
            q.image_url = data.get('image_url')
        if 'is_active' in data:
            q.is_active = bool(data['is_active'])

    db.session.commit()
    return jsonify({'code': 200, 'message': 'Saved', 'data': q.to_dict()})


@supply_bp.route('/supplier/product-requests', methods=['GET'])
@jwt_required()
@roles_required('supplier')
def supplier_list_product_requests():
    """Supplier portal: list my product listing requests."""
    uid = int(get_jwt_identity())
    user = User.query.get(uid)
    if not user or role_str(user.role) != 'supplier':
        return jsonify({'code': 403, 'message': 'Supplier permission required'}), 403
    if not user.supplier_id:
        return jsonify({'code': 400, 'message': 'Supplier account is not linked to a supplier company'}), 400

    reqs = SupplierProductRequest.query.filter_by(
        supplier_id=user.supplier_id
    ).order_by(SupplierProductRequest.created_at.desc()).all()
    return jsonify({'code': 200, 'message': 'Success', 'data': [r.to_dict() for r in reqs]})


@supply_bp.route('/supplier/product-requests', methods=['POST'])
@jwt_required()
@roles_required('supplier')
def supplier_create_product_request():
    """
    Supplier portal: submit a new product listing request.
    Body: {name, unit, category_id?, description?, unit_price, image_url?, remarks?}
    """
    uid = int(get_jwt_identity())
    user = User.query.get(uid)
    if not user or role_str(user.role) != 'supplier':
        return jsonify({'code': 403, 'message': 'Supplier permission required'}), 403
    if not user.supplier_id:
        return jsonify({'code': 400, 'message': 'Supplier account is not linked to a supplier company'}), 400

    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    unit = (data.get('unit') or 'piece').strip()
    unit_price = data.get('unit_price')
    if not name:
        return jsonify({'code': 400, 'message': 'name is required'}), 400
    if not unit:
        return jsonify({'code': 400, 'message': 'unit is required'}), 400
    if unit_price is None:
        return jsonify({'code': 400, 'message': 'unit_price is required'}), 400

    # category_id is optional; if provided must exist
    category_id = data.get('category_id')
    if category_id:
        cat = Category.query.get(category_id)
        if not cat:
            return jsonify({'code': 400, 'message': 'Invalid category_id'}), 400

    req = SupplierProductRequest(
        supplier_id=user.supplier_id,
        name=name,
        unit=unit,
        category_id=category_id,
        description=data.get('description'),
        unit_price=unit_price,
        image_url=data.get('image_url'),
        remarks=data.get('remarks'),
        status='pending'
    )
    db.session.add(req)
    db.session.commit()
    return jsonify({'code': 200, 'message': 'Submitted', 'data': req.to_dict()})


@supply_bp.route('', methods=['POST'])
@jwt_required()
@admin_required
def create_supply():
    """Create supply"""
    data = request.get_json()
    
    required_fields = ['name', 'unit', 'unit_price']
    for field in required_fields:
        if not data.get(field):
            return jsonify({'code': 400, 'message': f'{field} is required'}), 400
    
    supply = Supply(
        name=data['name'],
        category_id=data.get('category_id'),
        supplier_id=data.get('supplier_id'),
        unit=data['unit'],
        unit_price=data['unit_price'],
        image_url=data.get('image_url'),
        stock_quantity=data.get('stock_quantity', 0),
        min_stock_level=data.get('min_stock_level', 10),
        max_stock_level=data.get('max_stock_level', 1000),
        lead_time_days=data.get('lead_time_days', 7),
        description=data.get('description')
    )
    
    db.session.add(supply)
    db.session.commit()
    
    return jsonify({
        'code': 200,
        'message': 'Created successfully',
        'data': supply.to_dict()
    })


@supply_bp.route('/<int:supply_id>', methods=['PUT'])
@jwt_required()
@admin_required
def update_supply(supply_id):
    """Update supply"""
    supply = Supply.query.get(supply_id)
    if not supply:
        return jsonify({'code': 404, 'message': 'Supply not found'}), 404
    
    data = request.get_json()
    
    updatable_fields = [
        'name', 'category_id', 'supplier_id', 'unit', 'unit_price', 'image_url',
        'min_stock_level', 'max_stock_level', 'lead_time_days',
        'description', 'is_active'
    ]
    
    for field in updatable_fields:
        if field in data:
            setattr(supply, field, data[field])
    
    db.session.commit()
    
    return jsonify({
        'code': 200,
        'message': 'Updated successfully',
        'data': supply.to_dict()
    })


@supply_bp.route('/<int:supply_id>', methods=['DELETE'])
@jwt_required()
@admin_required
def delete_supply(supply_id):
    """Delete supply (soft delete)"""
    supply = Supply.query.get(supply_id)
    if not supply:
        return jsonify({'code': 404, 'message': 'Supply not found'}), 404
    
    supply.is_active = False
    db.session.commit()
    
    return jsonify({'code': 200, 'message': 'Deleted successfully'})
