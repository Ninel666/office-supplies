"""
Database Models
"""
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from app import db


class Department(db.Model):
    """Department table"""
    __tablename__ = 'department'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    description = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    users = db.relationship('User', backref='department', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description
        }


class User(db.Model):
    """User table (employees and admins)"""
    __tablename__ = 'user'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(50), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(100), nullable=False, unique=True)
    real_name = db.Column(db.String(50), nullable=False)
    phone = db.Column(db.String(20))
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    role = db.Column(db.Enum('employee', 'dept_manager', 'warehouse', 'purchaser', 'supplier', 'admin', 'super_admin'), default='employee')
    # If role == 'supplier', this links the login account to a Supplier company row.
    supplier_id = db.Column(db.Integer, db.ForeignKey('supplier.id'))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    supplier_company = db.relationship('Supplier', foreign_keys=[supplier_id])

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'real_name': self.real_name,
            'phone': self.phone,
            'department_id': self.department_id,
            'department_name': self.department.name if self.department else None,
            'role': self.role,
            'supplier_id': self.supplier_id,
            'supplier_name': self.supplier_company.name if self.supplier_company else None,
            'supplier_category_id': self.supplier_company.category_id if self.supplier_company else None,
            'supplier_category_name': self.supplier_company.category.name if (self.supplier_company and self.supplier_company.category) else None,
            'is_active': self.is_active
        }


class Supplier(db.Model):
    """Supplier table"""
    __tablename__ = 'supplier'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False)
    contact_person = db.Column(db.String(50))
    phone = db.Column(db.String(20))
    email = db.Column(db.String(100))
    address = db.Column(db.String(255))
    category_id = db.Column(db.Integer, db.ForeignKey('supplier_category.id'))
    payment_qr_url = db.Column(db.String(1024))
    is_active = db.Column(db.Boolean, default=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    creator = db.relationship('User', backref='suppliers_created', foreign_keys=[created_by_id])
    category = db.relationship('SupplierCategory', foreign_keys=[category_id])

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'contact_person': self.contact_person,
            'phone': self.phone,
            'email': self.email,
            'address': self.address,
            'category_id': self.category_id,
            'category_name': self.category.name if self.category else None,
            'payment_qr_url': self.payment_qr_url,
            'is_active': self.is_active,
            'created_by_id': self.created_by_id
        }


class SupplierCategory(db.Model):
    """Supplier category (classification/tagging)."""
    __tablename__ = 'supplier_category'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(80), nullable=False, unique=True)
    description = db.Column(db.String(255))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'is_active': self.is_active,
        }


class AuditLog(db.Model):
    """Admin audit log for key actions (demo-friendly)."""
    __tablename__ = 'audit_log'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    actor_user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    actor_role = db.Column(db.String(32))
    action = db.Column(db.String(80), nullable=False)
    entity_type = db.Column(db.String(80))
    entity_id = db.Column(db.Integer)
    detail_json = db.Column(db.Text)
    ip = db.Column(db.String(64))
    user_agent = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    actor = db.relationship('User', foreign_keys=[actor_user_id])

    def to_dict(self):
        return {
            'id': self.id,
            'actor_user_id': self.actor_user_id,
            'actor_name': self.actor.real_name if self.actor else None,
            'actor_role': self.actor_role,
            'action': self.action,
            'entity_type': self.entity_type,
            'entity_id': self.entity_id,
            'detail_json': self.detail_json,
            'ip': self.ip,
            'user_agent': self.user_agent,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class Category(db.Model):
    """Supply category table"""
    __tablename__ = 'category'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    description = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description
        }


class Supply(db.Model):
    """Office supplies inventory table"""
    __tablename__ = 'supply'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'))
    supplier_id = db.Column(db.Integer, db.ForeignKey('supplier.id'))
    unit = db.Column(db.String(20), nullable=False, default='piece')
    unit_price = db.Column(db.Numeric(10, 2), nullable=False, default=0.00)
    image_url = db.Column(db.String(512))
    stock_quantity = db.Column(db.Integer, nullable=False, default=0)
    min_stock_level = db.Column(db.Integer, nullable=False, default=10)
    max_stock_level = db.Column(db.Integer, default=1000)
    lead_time_days = db.Column(db.Integer, default=7)
    description = db.Column(db.String(255))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    category = db.relationship('Category', backref='supplies')
    supplier = db.relationship('Supplier', backref='supplies')

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'category_id': self.category_id,
            'category_name': self.category.name if self.category else None,
            'supplier_id': self.supplier_id,
            'supplier_name': self.supplier.name if self.supplier else None,
            'unit': self.unit,
            'unit_price': float(self.unit_price),
            'image_url': self.image_url,
            'stock_quantity': self.stock_quantity,
            'min_stock_level': self.min_stock_level,
            'max_stock_level': self.max_stock_level,
            'lead_time_days': self.lead_time_days,
            'description': self.description,
            'is_active': self.is_active,
            'is_low_stock': self.stock_quantity <= self.min_stock_level
        }


class SupplyQuote(db.Model):
    """Supplier quote for a supply item (enables multi-supplier price selection)."""
    __tablename__ = 'supply_quote'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    supply_id = db.Column(db.Integer, db.ForeignKey('supply.id'), nullable=False)
    supplier_id = db.Column(db.Integer, db.ForeignKey('supplier.id'), nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False, default=0.00)
    image_url = db.Column(db.String(512))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    supply = db.relationship('Supply', backref='quotes')
    supplier = db.relationship('Supplier', backref='quotes')

    __table_args__ = (
        db.UniqueConstraint('supply_id', 'supplier_id', name='uq_supply_supplier_quote'),
    )

    def to_dict(self):
        return {
            'id': self.id,
            'supply_id': self.supply_id,
            'supplier_id': self.supplier_id,
            'supplier_name': self.supplier.name if self.supplier else None,
            'unit_price': float(self.unit_price),
            'image_url': self.image_url,
            'is_active': self.is_active
        }


class SupplyFeedback(db.Model):
    """Employee feedback on a catalog supply (quality, suggestions, issues)."""
    __tablename__ = 'supply_feedback'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    supply_id = db.Column(db.Integer, db.ForeignKey('supply.id'), nullable=False)
    # Optional: if feedback is created from a purchase order receiving flow, link to supplier/order.
    supplier_id = db.Column(db.Integer, db.ForeignKey('supplier.id'))
    purchase_order_id = db.Column(db.Integer, db.ForeignKey('purchase_order.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    rating = db.Column(db.Integer)  # 1–5, optional
    comment = db.Column(db.Text, nullable=False)
    damage_quantity_claimed = db.Column(db.Integer)  # optional: reporter says N units damaged
    damage_quantity_deducted = db.Column(db.Integer, nullable=False, default=0)
    damage_handled_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    damage_handled_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    supply = db.relationship('Supply', backref='feedbacks')
    supplier = db.relationship('Supplier', foreign_keys=[supplier_id])
    purchase_order = db.relationship('PurchaseOrder', foreign_keys=[purchase_order_id])
    user = db.relationship('User', foreign_keys=[user_id], backref='supply_feedbacks')
    damage_handler = db.relationship('User', foreign_keys=[damage_handled_by_id])

    def to_dict(self):
        return {
            'id': self.id,
            'supply_id': self.supply_id,
            'supply_name': self.supply.name if self.supply else None,
            'supplier_id': self.supplier_id,
            'supplier_name': self.supplier.name if self.supplier else None,
            'purchase_order_id': self.purchase_order_id,
            'purchase_order_no': self.purchase_order.order_no if self.purchase_order else None,
            'user_id': self.user_id,
            'user_real_name': self.user.real_name if self.user else None,
            'department_name': self.user.department.name if self.user and self.user.department else None,
            'rating': self.rating,
            'comment': self.comment,
            'damage_quantity_claimed': self.damage_quantity_claimed,
            'damage_quantity_deducted': int(self.damage_quantity_deducted or 0),
            'damage_pending': (
                (self.damage_quantity_claimed or 0) > int(self.damage_quantity_deducted or 0)
            ),
            'damage_handled_at': self.damage_handled_at.isoformat() if self.damage_handled_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class SupplierProductRequest(db.Model):
    """Supplier-submitted product listing request (admin reviews before creating Supply)."""
    __tablename__ = 'supplier_product_request'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey('supplier.id'), nullable=False)

    name = db.Column(db.String(100), nullable=False)
    unit = db.Column(db.String(20), nullable=False, default='piece')
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'))
    description = db.Column(db.String(255))

    unit_price = db.Column(db.Numeric(10, 2), nullable=False, default=0.00)
    image_url = db.Column(db.String(512))
    remarks = db.Column(db.Text)

    status = db.Column(db.Enum('pending', 'approved', 'rejected'), default='pending')
    admin_comment = db.Column(db.Text)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    supplier = db.relationship('Supplier', backref='product_requests')
    category = db.relationship('Category')

    def to_dict(self):
        return {
            'id': self.id,
            'supplier_id': self.supplier_id,
            'supplier_name': self.supplier.name if self.supplier else None,
            'name': self.name,
            'unit': self.unit,
            'category_id': self.category_id,
            'category_name': self.category.name if self.category else None,
            'description': self.description,
            'unit_price': float(self.unit_price),
            'image_url': self.image_url,
            'remarks': self.remarks,
            'status': self.status,
            'admin_comment': self.admin_comment,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }


class ApprovalFlow(db.Model):
    """Approval flow configuration (state machine)"""
    __tablename__ = 'approval_flow'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    level = db.Column(db.Integer, nullable=False, unique=True)
    level_name = db.Column(db.String(50), nullable=False)
    next_level = db.Column(db.Integer)
    reject_level = db.Column(db.Integer, default=0)
    required_role = db.Column(db.Enum('employee', 'dept_manager', 'warehouse', 'purchaser', 'supplier', 'admin', 'super_admin'), nullable=False)
    description = db.Column(db.String(255))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'level': self.level,
            'level_name': self.level_name,
            'next_level': self.next_level,
            'reject_level': self.reject_level,
            'required_role': self.required_role,
            'description': self.description,
            'is_active': self.is_active
        }


class ProcurementRequest(db.Model):
    """Procurement request table"""
    __tablename__ = 'procurement_request'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    request_no = db.Column(db.String(50), nullable=False, unique=True)
    requester_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    purpose = db.Column(db.String(255), nullable=False)
    total_amount = db.Column(db.Numeric(12, 2), default=0.00)
    status = db.Column(db.Integer, default=0)
    current_approver_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    priority = db.Column(db.Enum('low', 'medium', 'high', 'urgent'), default='medium')
    expected_date = db.Column(db.Date)
    remarks = db.Column(db.Text)
    # True if closed with at least one line short (rest is covered by warehouse replenishment, not this PR).
    partial_fulfillment = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    requester = db.relationship('User', foreign_keys=[requester_id], backref='requests')
    department = db.relationship('Department', backref='requests')
    current_approver = db.relationship('User', foreign_keys=[current_approver_id])
    items = db.relationship('ProcurementItem', backref='request', cascade='all, delete-orphan')

    # 0–20: approval pipeline. 40–90: post-approval fulfillment. 30 legacy “completed” before fulfillment workflow.
    STATUS_MAP = {
        0: 'Submitted',
        10: 'Department Review',
        20: 'Admin Review',
        30: 'Completed (legacy)',
        40: 'Approved — Await warehouse pickup',
        50: 'In Transit (tracking registered)',
        70: 'Received & Stocked',
        90: 'Issued to Department — Closed',
        -1: 'Rejected'
    }

    def to_dict(self):
        return {
            'id': self.id,
            'request_no': self.request_no,
            'requester_id': self.requester_id,
            'requester_name': self.requester.real_name if self.requester else None,
            'department_id': self.department_id,
            'department_name': self.department.name if self.department else None,
            'purpose': self.purpose,
            'total_amount': float(self.total_amount),
            'status': self.status,
            'status_name': self.STATUS_MAP.get(self.status, 'Unknown'),
            'priority': self.priority,
            'expected_date': self.expected_date.isoformat() if self.expected_date else None,
            'remarks': self.remarks,
            'partial_fulfillment': bool(self.partial_fulfillment),
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'items': [item.to_dict() for item in self.items]
        }


class ProcurementItem(db.Model):
    """Procurement request item table"""
    __tablename__ = 'procurement_item'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    request_id = db.Column(db.Integer, db.ForeignKey('procurement_request.id'), nullable=False)
    supply_id = db.Column(db.Integer, db.ForeignKey('supply.id'), nullable=False)
    supplier_id = db.Column(db.Integer, db.ForeignKey('supplier.id'))
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    subtotal = db.Column(db.Numeric(12, 2), nullable=False)
    remarks = db.Column(db.String(255))
    quantity_issued_from_stock = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    supply = db.relationship('Supply', backref='procurement_items')
    supplier = db.relationship('Supplier', backref='procurement_items')

    def to_dict(self):
        issued = int(self.quantity_issued_from_stock or 0)
        qty = int(self.quantity or 0)
        return {
            'id': self.id,
            'request_id': self.request_id,
            'supply_id': self.supply_id,
            'supply_name': self.supply.name if self.supply else None,
            'supplier_id': self.supplier_id,
            'supplier_name': self.supplier.name if self.supplier else None,
            'quantity': qty,
            'quantity_issued_from_stock': issued,
            'quantity_remaining': max(0, qty - issued),
            'unit_price': float(self.unit_price),
            'subtotal': float(self.subtotal),
            'remarks': self.remarks
        }


class ProcurementShipment(db.Model):
    """Purchaser-registered shipment / tracking for an approved procurement request."""
    __tablename__ = 'procurement_shipment'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    request_id = db.Column(db.Integer, db.ForeignKey('procurement_request.id'), nullable=False)
    tracking_no = db.Column(db.String(120), nullable=False)
    carrier_name = db.Column(db.String(100))
    notes = db.Column(db.String(500))
    registered_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    request = db.relationship('ProcurementRequest', backref='shipments')
    registrant = db.relationship('User', foreign_keys=[registered_by_id])

    def to_dict(self):
        return {
            'id': self.id,
            'request_id': self.request_id,
            'tracking_no': self.tracking_no,
            'carrier_name': self.carrier_name,
            'notes': self.notes,
            'registered_by_id': self.registered_by_id,
            'registered_by_name': self.registrant.real_name if self.registrant else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class ProcurementReceipt(db.Model):
    """Warehouse inspection + receiving record for a request (after goods arrive)."""
    __tablename__ = 'procurement_receipt'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    request_id = db.Column(db.Integer, db.ForeignKey('procurement_request.id'), nullable=False)
    shipment_id = db.Column(db.Integer, db.ForeignKey('procurement_shipment.id'))
    inspector_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    overall_remarks = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    request = db.relationship('ProcurementRequest', backref='receipts')
    shipment = db.relationship('ProcurementShipment', backref='receipts')
    inspector = db.relationship('User', foreign_keys=[inspector_id])
    lines = db.relationship(
        'ProcurementReceiptLine', backref='receipt', cascade='all, delete-orphan'
    )

    def to_dict(self):
        return {
            'id': self.id,
            'request_id': self.request_id,
            'shipment_id': self.shipment_id,
            'inspector_id': self.inspector_id,
            'inspector_name': self.inspector.real_name if self.inspector else None,
            'overall_remarks': self.overall_remarks,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'lines': [ln.to_dict() for ln in self.lines],
        }


class ProcurementReceiptLine(db.Model):
    """Per–line item: received quantity and quality/discrepancy."""
    __tablename__ = 'procurement_receipt_line'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    receipt_id = db.Column(db.Integer, db.ForeignKey('procurement_receipt.id'), nullable=False)
    procurement_item_id = db.Column(db.Integer, db.ForeignKey('procurement_item.id'), nullable=False)
    quantity_received = db.Column(db.Integer, nullable=False, default=0)
    quality_status = db.Column(db.String(20), nullable=False)  # ok, partial, fail
    discrepancy_note = db.Column(db.String(500))

    procurement_item = db.relationship('ProcurementItem', backref='receipt_lines')

    def to_dict(self):
        pi = self.procurement_item
        return {
            'id': self.id,
            'receipt_id': self.receipt_id,
            'procurement_item_id': self.procurement_item_id,
            'supply_id': pi.supply_id if pi else None,
            'supply_name': pi.supply.name if pi and pi.supply else None,
            'quantity_ordered': pi.quantity if pi else None,
            'quantity_received': self.quantity_received,
            'quality_status': self.quality_status,
            'discrepancy_note': self.discrepancy_note,
        }


class ProcurementRequestShortfall(db.Model):
    """Quantity still owed on a closed/partially picked employee request (inventory was insufficient)."""
    __tablename__ = 'procurement_request_shortfall'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    request_id = db.Column(db.Integer, db.ForeignKey('procurement_request.id'), nullable=False)
    procurement_item_id = db.Column(db.Integer, db.ForeignKey('procurement_item.id'), nullable=False)
    quantity_owed = db.Column(db.Integer, nullable=False)
    resolved = db.Column(db.Boolean, default=False)
    resolved_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    request = db.relationship('ProcurementRequest', backref='shortfalls')
    procurement_item = db.relationship('ProcurementItem', backref='shortfalls')

    def to_dict(self):
        pi = self.procurement_item
        return {
            'id': self.id,
            'request_id': self.request_id,
            'request_no': self.request.request_no if self.request else None,
            'procurement_item_id': self.procurement_item_id,
            'supply_id': pi.supply_id if pi else None,
            'supply_name': pi.supply.name if pi and pi.supply else None,
            'quantity_owed': self.quantity_owed,
            'resolved': self.resolved,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class ApprovalHistory(db.Model):
    """Approval history table"""
    __tablename__ = 'approval_history'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    request_id = db.Column(db.Integer, db.ForeignKey('procurement_request.id'), nullable=False)
    approver_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    from_status = db.Column(db.Integer, nullable=False)
    to_status = db.Column(db.Integer, nullable=False)
    action = db.Column(db.Enum('approve', 'reject', 'return'), nullable=False)
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    request = db.relationship('ProcurementRequest', backref='approval_history')
    approver = db.relationship('User', backref='approvals')

    def to_dict(self):
        return {
            'id': self.id,
            'request_id': self.request_id,
            'approver_id': self.approver_id,
            'approver_name': self.approver.real_name if self.approver else None,
            'from_status': self.from_status,
            'to_status': self.to_status,
            'action': self.action,
            'comment': self.comment,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class StockTransaction(db.Model):
    """Stock transaction table (inventory in/out records)"""
    __tablename__ = 'stock_transaction'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    supply_id = db.Column(db.Integer, db.ForeignKey('supply.id'), nullable=False)
    transaction_type = db.Column(db.Enum('in', 'out', 'adjust', 'return'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    before_quantity = db.Column(db.Integer, nullable=False)
    after_quantity = db.Column(db.Integer, nullable=False)
    reference_type = db.Column(db.String(50))
    reference_id = db.Column(db.Integer)
    operator_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    remarks = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    supply = db.relationship('Supply', backref='transactions')
    operator = db.relationship('User', backref='stock_operations')

    TYPE_MAP = {'in': 'Stock In', 'out': 'Stock Out', 'adjust': 'Adjustment', 'return': 'Return'}

    def to_dict(self):
        return {
            'id': self.id,
            'supply_id': self.supply_id,
            'supply_name': self.supply.name if self.supply else None,
            'transaction_type': self.transaction_type,
            'type_name': self.TYPE_MAP.get(self.transaction_type, 'Unknown'),
            'quantity': self.quantity,
            'before_quantity': self.before_quantity,
            'after_quantity': self.after_quantity,
            'operator_id': self.operator_id,
            'operator_name': self.operator.real_name if self.operator else None,
            'remarks': self.remarks,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class StockAlert(db.Model):
    """Stock alert table (low stock warnings)"""
    __tablename__ = 'stock_alert'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    supply_id = db.Column(db.Integer, db.ForeignKey('supply.id'), nullable=False)
    alert_type = db.Column(db.Enum('low_stock', 'out_of_stock', 'overstock'), nullable=False)
    current_stock = db.Column(db.Integer, nullable=False)
    threshold = db.Column(db.Integer, nullable=False)
    suggested_quantity = db.Column(db.Integer)
    is_resolved = db.Column(db.Boolean, default=False)
    resolved_at = db.Column(db.DateTime)
    resolved_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    supply = db.relationship('Supply', backref='alerts')
    resolver = db.relationship('User', backref='resolved_alerts')

    ALERT_TYPE_MAP = {'low_stock': 'Low Stock', 'out_of_stock': 'Out of Stock', 'overstock': 'Overstock'}

    def to_dict(self):
        return {
            'id': self.id,
            'supply_id': self.supply_id,
            'supply_name': self.supply.name if self.supply else None,
            'alert_type': self.alert_type,
            'alert_type_name': self.ALERT_TYPE_MAP.get(self.alert_type, 'Unknown'),
            'current_stock': self.current_stock,
            'threshold': self.threshold,
            'suggested_quantity': self.suggested_quantity,
            'is_resolved': self.is_resolved,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class DailyConsumption(db.Model):
    """Daily consumption record table (for sliding average calculation)"""
    __tablename__ = 'daily_consumption'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    supply_id = db.Column(db.Integer, db.ForeignKey('supply.id'), nullable=False)
    consumption_date = db.Column(db.Date, nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    supply = db.relationship('Supply', backref='daily_consumptions')

    __table_args__ = (
        db.UniqueConstraint('supply_id', 'consumption_date', name='uq_supply_date'),
    )


class Notification(db.Model):
    """In-app notification table"""
    __tablename__ = 'notification'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    title = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text, nullable=False)
    type = db.Column(db.Enum('approval', 'stock_alert', 'system', 'procurement'), default='system')
    is_read = db.Column(db.Boolean, default=False)
    related_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref='notifications')

    TYPE_MAP = {
        'approval': 'Approval Notice',
        'stock_alert': 'Stock Alert',
        'system': 'System Notice',
        'procurement': 'Procurement Notice'
    }

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'title': self.title,
            'content': self.content,
            'type': self.type,
            'type_name': self.TYPE_MAP.get(self.type, 'Notice'),
            'is_read': self.is_read,
            'related_id': self.related_id,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class RestockRequest(db.Model):
    """Warehouse-initiated restock request (approval-gated handoff to purchasing)."""
    __tablename__ = 'restock_request'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    request_no = db.Column(db.String(50), nullable=False, unique=True)
    requester_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    status = db.Column(db.Enum('submitted', 'approved', 'rejected', 'converted'), default='submitted')
    remarks = db.Column(db.Text)
    approved_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    approved_at = db.Column(db.DateTime)
    rejected_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    rejected_at = db.Column(db.DateTime)
    admin_comment = db.Column(db.Text)
    procurement_plan_id = db.Column(db.Integer, db.ForeignKey('procurement_plan.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    requester = db.relationship('User', foreign_keys=[requester_id])
    approver = db.relationship('User', foreign_keys=[approved_by_id])
    rejector = db.relationship('User', foreign_keys=[rejected_by_id])
    procurement_plan = db.relationship('ProcurementPlan', foreign_keys=[procurement_plan_id])
    items = db.relationship('RestockRequestItem', backref='request', cascade='all, delete-orphan')

    STATUS_MAP = {
        'submitted': 'Submitted',
        'approved': 'Approved',
        'rejected': 'Rejected',
        'converted': 'Converted to procurement plan',
    }

    def to_dict(self):
        return {
            'id': self.id,
            'request_no': self.request_no,
            'requester_id': self.requester_id,
            'requester_name': self.requester.real_name if self.requester else None,
            'status': self.status,
            'status_name': self.STATUS_MAP.get(self.status, self.status),
            'remarks': self.remarks,
            'admin_comment': self.admin_comment,
            'approved_by_id': self.approved_by_id,
            'approved_by_name': self.approver.real_name if self.approver else None,
            'approved_at': self.approved_at.isoformat() if self.approved_at else None,
            'rejected_by_id': self.rejected_by_id,
            'rejected_by_name': self.rejector.real_name if self.rejector else None,
            'rejected_at': self.rejected_at.isoformat() if self.rejected_at else None,
            'procurement_plan_id': self.procurement_plan_id,
            'procurement_plan_no': self.procurement_plan.plan_no if self.procurement_plan else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'items': [i.to_dict() for i in self.items],
        }


class RestockRequestItem(db.Model):
    """Restock request line item."""
    __tablename__ = 'restock_request_item'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    request_id = db.Column(db.Integer, db.ForeignKey('restock_request.id'), nullable=False)
    supply_id = db.Column(db.Integer, db.ForeignKey('supply.id'), nullable=False)
    suggested_quantity = db.Column(db.Integer)
    quantity = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    supply = db.relationship('Supply', backref='restock_items')

    def to_dict(self):
        return {
            'id': self.id,
            'request_id': self.request_id,
            'supply_id': self.supply_id,
            'supply_name': self.supply.name if self.supply else None,
            'suggested_quantity': self.suggested_quantity,
            'quantity': self.quantity,
            'reason': self.reason,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class PurchaseOrder(db.Model):
    """Purchase order issued to a supplier (payment proof + shipping + warehouse receipt)."""
    __tablename__ = 'purchase_order'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    order_no = db.Column(db.String(50), nullable=False, unique=True)
    plan_id = db.Column(db.Integer, db.ForeignKey('procurement_plan.id'), nullable=False)
    supplier_id = db.Column(db.Integer, db.ForeignKey('supplier.id'), nullable=False)

    status = db.Column(db.Enum(
        'submitted',
        'pay_proof_uploaded',
        'payment_confirmed',
        'shipped',
        'received',
        'stocked_in',
        'cancelled',
    ), default='submitted')

    pay_proof_url = db.Column(db.String(1024))
    pay_comment = db.Column(db.Text)

    tracking_no = db.Column(db.String(100))
    carrier_name = db.Column(db.String(100))

    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    payment_confirmed_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    shipped_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    received_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))

    payment_confirmed_at = db.Column(db.DateTime)
    shipped_at = db.Column(db.DateTime)
    received_at = db.Column(db.DateTime)
    stocked_in_at = db.Column(db.DateTime)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    plan = db.relationship('ProcurementPlan', foreign_keys=[plan_id], backref='purchase_orders')
    supplier = db.relationship('Supplier', foreign_keys=[supplier_id])
    creator = db.relationship('User', foreign_keys=[created_by_id])
    payment_confirmer = db.relationship('User', foreign_keys=[payment_confirmed_by_id])
    shipper = db.relationship('User', foreign_keys=[shipped_by_id])
    receiver = db.relationship('User', foreign_keys=[received_by_id])

    items = db.relationship('PurchaseOrderItem', backref='order', cascade='all, delete-orphan')

    STATUS_MAP = {
        'submitted': 'Submitted',
        'pay_proof_uploaded': 'Payment proof uploaded',
        'payment_confirmed': 'Payment confirmed',
        'shipped': 'Shipped',
        'received': 'Received',
        'stocked_in': 'Stocked in',
        'cancelled': 'Cancelled',
    }

    def to_dict(self):
        return {
            'id': self.id,
            'order_no': self.order_no,
            'plan_id': self.plan_id,
            'plan_no': self.plan.plan_no if self.plan else None,
            'supplier_id': self.supplier_id,
            'supplier_name': self.supplier.name if self.supplier else None,
            'supplier_payment_qr_url': self.supplier.payment_qr_url if self.supplier else None,
            'status': self.status,
            'status_name': self.STATUS_MAP.get(self.status, self.status),
            'pay_proof_url': self.pay_proof_url,
            'pay_comment': self.pay_comment,
            'tracking_no': self.tracking_no,
            'carrier_name': self.carrier_name,
            'created_by_id': self.created_by_id,
            'created_by_name': self.creator.real_name if self.creator else None,
            'payment_confirmed_by_id': self.payment_confirmed_by_id,
            'payment_confirmed_by_name': self.payment_confirmer.real_name if self.payment_confirmer else None,
            'shipped_by_id': self.shipped_by_id,
            'shipped_by_name': self.shipper.real_name if self.shipper else None,
            'received_by_id': self.received_by_id,
            'received_by_name': self.receiver.real_name if self.receiver else None,
            'payment_confirmed_at': self.payment_confirmed_at.isoformat() if self.payment_confirmed_at else None,
            'shipped_at': self.shipped_at.isoformat() if self.shipped_at else None,
            'received_at': self.received_at.isoformat() if self.received_at else None,
            'stocked_in_at': self.stocked_in_at.isoformat() if self.stocked_in_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'items': [i.to_dict() for i in self.items],
        }


class PurchaseOrderItem(db.Model):
    """Purchase order line item (supply + quantities)."""
    __tablename__ = 'purchase_order_item'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    order_id = db.Column(db.Integer, db.ForeignKey('purchase_order.id'), nullable=False)
    plan_item_id = db.Column(db.Integer, db.ForeignKey('procurement_plan_item.id'))
    supply_id = db.Column(db.Integer, db.ForeignKey('supply.id'), nullable=False)

    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False, default=0.00)
    subtotal = db.Column(db.Numeric(12, 2), nullable=False, default=0.00)
    received_quantity = db.Column(db.Integer, default=0)
    remarks = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    supply = db.relationship('Supply', foreign_keys=[supply_id])
    plan_item = db.relationship('ProcurementPlanItem', foreign_keys=[plan_item_id])

    def to_dict(self):
        return {
            'id': self.id,
            'order_id': self.order_id,
            'plan_item_id': self.plan_item_id,
            'supply_id': self.supply_id,
            'supply_name': self.supply.name if self.supply else None,
            'quantity': self.quantity,
            'unit_price': float(self.unit_price),
            'subtotal': float(self.subtotal),
            'received_quantity': int(self.received_quantity or 0),
            'remarks': self.remarks,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class ProcurementPlan(db.Model):
    """Procurement plan table - purchaser consolidates requests into a plan"""
    __tablename__ = 'procurement_plan'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    plan_no = db.Column(db.String(50), nullable=False, unique=True)
    purchaser_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    supplier_id = db.Column(db.Integer, db.ForeignKey('supplier.id'))
    title = db.Column(db.String(200), nullable=False)
    total_amount = db.Column(db.Numeric(12, 2), default=0.00)
    status = db.Column(
        db.Enum('draft', 'ordered', 'partial', 'completed', 'cancelled'),
        default='draft'
    )
    expected_delivery = db.Column(db.Date)
    actual_delivery = db.Column(db.Date)
    remarks = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    purchaser = db.relationship('User', backref='procurement_plans')
    supplier = db.relationship('Supplier', backref='procurement_plans')
    items = db.relationship('ProcurementPlanItem', backref='plan', cascade='all, delete-orphan')

    STATUS_MAP = {
        'draft': 'Draft',
        'ordered': 'Ordered',
        'partial': 'Partially Received',
        'completed': 'Completed',
        'cancelled': 'Cancelled'
    }

    def to_dict(self):
        return {
            'id': self.id,
            'plan_no': self.plan_no,
            'purchaser_id': self.purchaser_id,
            'purchaser_name': self.purchaser.real_name if self.purchaser else None,
            'supplier_id': self.supplier_id,
            'supplier_name': self.supplier.name if self.supplier else None,
            'title': self.title,
            'total_amount': float(self.total_amount),
            'status': self.status,
            'status_name': self.STATUS_MAP.get(self.status, 'Unknown'),
            'expected_delivery': self.expected_delivery.isoformat() if self.expected_delivery else None,
            'actual_delivery': self.actual_delivery.isoformat() if self.actual_delivery else None,
            'remarks': self.remarks,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'items': [item.to_dict() for item in self.items]
        }


class ProcurementPlanItem(db.Model):
    """Procurement plan line item"""
    __tablename__ = 'procurement_plan_item'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    plan_id = db.Column(db.Integer, db.ForeignKey('procurement_plan.id'), nullable=False)
    supply_id = db.Column(db.Integer, db.ForeignKey('supply.id'), nullable=False)
    request_item_id = db.Column(db.Integer, db.ForeignKey('procurement_item.id'))
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    subtotal = db.Column(db.Numeric(12, 2), nullable=False)
    received_quantity = db.Column(db.Integer, default=0)
    remarks = db.Column(db.String(255))

    supply = db.relationship('Supply', backref='plan_items')

    def to_dict(self):
        return {
            'id': self.id,
            'plan_id': self.plan_id,
            'supply_id': self.supply_id,
            'supply_name': self.supply.name if self.supply else None,
            'quantity': self.quantity,
            'unit_price': float(self.unit_price),
            'subtotal': float(self.subtotal),
            'received_quantity': self.received_quantity,
            'remarks': self.remarks
        }


class StocktakeOrder(db.Model):
    """Stocktake order - warehouse staff creates to reconcile physical vs book inventory"""
    __tablename__ = 'stocktake_order'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    order_no = db.Column(db.String(50), nullable=False, unique=True)
    operator_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    status = db.Column(db.Enum('in_progress', 'completed'), default='in_progress')
    remarks = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)

    operator = db.relationship('User', backref='stocktakes')
    items = db.relationship('StocktakeItem', backref='order', cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'order_no': self.order_no,
            'operator_id': self.operator_id,
            'operator_name': self.operator.real_name if self.operator else None,
            'status': self.status,
            'remarks': self.remarks,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'items': [item.to_dict() for item in self.items]
        }


class StocktakeItem(db.Model):
    """Stocktake line item - one row per supply being counted"""
    __tablename__ = 'stocktake_item'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    order_id = db.Column(db.Integer, db.ForeignKey('stocktake_order.id'), nullable=False)
    supply_id = db.Column(db.Integer, db.ForeignKey('supply.id'), nullable=False)
    book_quantity = db.Column(db.Integer, nullable=False)
    actual_quantity = db.Column(db.Integer)
    difference = db.Column(db.Integer)
    remarks = db.Column(db.String(255))

    supply = db.relationship('Supply', backref='stocktake_items')

    def to_dict(self):
        return {
            'id': self.id,
            'order_id': self.order_id,
            'supply_id': self.supply_id,
            'supply_name': self.supply.name if self.supply else None,
            'book_quantity': self.book_quantity,
            'actual_quantity': self.actual_quantity,
            'difference': self.difference,
            'remarks': self.remarks
        }