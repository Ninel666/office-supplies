"""
Office Supplies Procurement and Inventory Management System - Flask Backend
"""
from flask import Flask
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from config import Config
import redis
import logging

db = SQLAlchemy()
jwt = JWTManager()
redis_client = None

log = logging.getLogger(__name__)


def _ensure_supplier_created_by_column(app):
    """If DB was created before Supplier.created_by_id existed, add column (avoids 500 on GET /suppliers)."""
    with app.app_context():
        try:
            from sqlalchemy import inspect, text

            insp = inspect(db.engine)
            if 'supplier' not in insp.get_table_names():
                return
            cols = {c['name'] for c in insp.get_columns('supplier')}
            if 'created_by_id' in cols:
                return
            dialect = db.engine.dialect.name
            with db.engine.begin() as conn:
                if dialect == 'mysql':
                    conn.execute(text('ALTER TABLE supplier ADD COLUMN created_by_id INT NULL'))
                else:
                    conn.execute(text('ALTER TABLE supplier ADD COLUMN created_by_id INTEGER'))
            if dialect == 'mysql':
                try:
                    with db.engine.begin() as conn:
                        conn.execute(text(
                            'ALTER TABLE supplier ADD CONSTRAINT fk_supplier_created_by '
                            'FOREIGN KEY (created_by_id) REFERENCES user(id)'
                        ))
                except Exception as fk_err:
                    log.warning('supplier.created_by_id FK skipped: %s', fk_err)
            log.info('Added supplier.created_by_id column (schema patch).')
        except Exception as e:
            log.warning('Schema patch supplier.created_by_id failed: %s', e)


def _ensure_supplier_payment_qr_column(app):
    """Add supplier.payment_qr_url if missing (demo payment QR image)."""
    with app.app_context():
        try:
            from sqlalchemy import inspect, text
            insp = inspect(db.engine)
            if 'supplier' not in insp.get_table_names():
                return
            cols = [c['name'] for c in insp.get_columns('supplier')]
            if 'payment_qr_url' in cols:
                return
            dialect = db.engine.dialect.name
            with db.engine.begin() as conn:
                if dialect == 'mysql':
                    conn.execute(text('ALTER TABLE supplier ADD COLUMN payment_qr_url VARCHAR(1024) NULL'))
                else:
                    conn.execute(text('ALTER TABLE supplier ADD COLUMN payment_qr_url VARCHAR(1024)'))
            log.info('Added supplier.payment_qr_url column (schema patch).')
        except Exception as e:
            log.warning('Schema patch supplier.payment_qr_url failed: %s', e)

def _ensure_supplier_category_schema(app):
    """Create supplier_category table and supplier.category_id if missing."""
    with app.app_context():
        try:
            from sqlalchemy import inspect, text
            insp = inspect(db.engine)
            dialect = db.engine.dialect.name
            tables = set(insp.get_table_names())

            if 'supplier_category' not in tables:
                if dialect == 'mysql':
                    with db.engine.begin() as conn:
                        conn.execute(text("""
                            CREATE TABLE IF NOT EXISTS supplier_category (
                                id INT AUTO_INCREMENT PRIMARY KEY,
                                name VARCHAR(80) NOT NULL UNIQUE,
                                description VARCHAR(255),
                                is_active TINYINT(1) NOT NULL DEFAULT 1,
                                created_at DATETIME,
                                updated_at DATETIME
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                        """))
                else:
                    db.create_all()
                log.info('Created supplier_category table (schema patch).')

            # Add supplier.category_id column
            if 'supplier' in tables:
                cols = {c['name'] for c in insp.get_columns('supplier')}
                if 'category_id' not in cols:
                    with db.engine.begin() as conn:
                        if dialect == 'mysql':
                            conn.execute(text('ALTER TABLE supplier ADD COLUMN category_id INT NULL'))
                        else:
                            conn.execute(text('ALTER TABLE supplier ADD COLUMN category_id INTEGER'))
                    if dialect == 'mysql':
                        try:
                            with db.engine.begin() as conn:
                                conn.execute(text(
                                    'ALTER TABLE supplier ADD CONSTRAINT fk_supplier_category '
                                    'FOREIGN KEY (category_id) REFERENCES supplier_category(id)'
                                ))
                        except Exception as fk_err:
                            log.warning('supplier.category_id FK skipped: %s', fk_err)
                    log.info('Added supplier.category_id (schema patch).')

            # Seed demo categories if table is empty.
            try:
                from app.models import SupplierCategory

                if 'supplier_category' in insp.get_table_names():
                    existing = SupplierCategory.query.limit(1).all()
                    if not existing:
                        seeds = [
                            ('食物', 'Food suppliers'),
                            ('文具', 'Stationery and office supplies'),
                            ('饮用水', 'Bottled water / beverages'),
                        ]
                        for name, desc in seeds:
                            db.session.add(SupplierCategory(name=name, description=desc, is_active=True))
                        db.session.commit()
                        log.info('Seeded supplier_category demo rows.')
            except Exception as seed_err:
                db.session.rollback()
                log.warning('Seed supplier_category skipped: %s', seed_err)
        except Exception as e:
            log.warning('Schema patch supplier category failed: %s', e)


def _ensure_supply_feedback_link_columns(app):
    """Add supply_feedback.supplier_id and supply_feedback.purchase_order_id if missing."""
    with app.app_context():
        try:
            from sqlalchemy import inspect, text
            insp = inspect(db.engine)
            if 'supply_feedback' not in insp.get_table_names():
                return
            cols = {c['name'] for c in insp.get_columns('supply_feedback')}
            dialect = db.engine.dialect.name
            with db.engine.begin() as conn:
                if 'supplier_id' not in cols:
                    if dialect == 'mysql':
                        conn.execute(text('ALTER TABLE supply_feedback ADD COLUMN supplier_id INT NULL'))
                    else:
                        conn.execute(text('ALTER TABLE supply_feedback ADD COLUMN supplier_id INTEGER'))
                if 'purchase_order_id' not in cols:
                    if dialect == 'mysql':
                        conn.execute(text('ALTER TABLE supply_feedback ADD COLUMN purchase_order_id INT NULL'))
                    else:
                        conn.execute(text('ALTER TABLE supply_feedback ADD COLUMN purchase_order_id INTEGER'))
            log.info('Added supply_feedback supplier/order link columns (schema patch).')
        except Exception as e:
            log.warning('Schema patch supply_feedback link columns failed: %s', e)

def _ensure_audit_log_schema(app):
    """Create audit_log table if missing."""
    with app.app_context():
        try:
            from sqlalchemy import inspect, text
            insp = inspect(db.engine)
            dialect = db.engine.dialect.name
            tables = set(insp.get_table_names())
            if 'audit_log' in tables:
                return
            if dialect == 'mysql':
                with db.engine.begin() as conn:
                    conn.execute(text("""
                        CREATE TABLE IF NOT EXISTS audit_log (
                            id INT AUTO_INCREMENT PRIMARY KEY,
                            actor_user_id INT NULL,
                            actor_role VARCHAR(32) NULL,
                            action VARCHAR(80) NOT NULL,
                            entity_type VARCHAR(80) NULL,
                            entity_id INT NULL,
                            detail_json TEXT NULL,
                            ip VARCHAR(64) NULL,
                            user_agent VARCHAR(255) NULL,
                            created_at DATETIME NULL,
                            INDEX idx_audit_created_at(created_at),
                            INDEX idx_audit_action(action),
                            INDEX idx_audit_entity(entity_type, entity_id),
                            CONSTRAINT fk_audit_actor FOREIGN KEY (actor_user_id) REFERENCES user(id)
                        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                    """))
            else:
                db.create_all()
            log.info('Created audit_log table (schema patch).')
        except Exception as e:
            log.warning('Schema patch audit_log failed: %s', e)

def _ensure_supply_quote_schema(app):
    """
    Ensure quote-related schema exists for multi-supplier pricing:
    - Table: supply_quote
    - Column: procurement_item.supplier_id
    Also backfills a legacy quote from supply.supplier_id + supply.unit_price when present.
    """
    with app.app_context():
        try:
            from sqlalchemy import inspect, text

            insp = inspect(db.engine)
            dialect = db.engine.dialect.name
            tables = set(insp.get_table_names())

            # 1) Create supply_quote table if missing
            if 'supply_quote' not in tables:
                if dialect == 'mysql':
                    with db.engine.begin() as conn:
                        conn.execute(text("""
                            CREATE TABLE IF NOT EXISTS supply_quote (
                                id INT AUTO_INCREMENT PRIMARY KEY,
                                supply_id INT NOT NULL,
                                supplier_id INT NOT NULL,
                                unit_price DECIMAL(10,2) NOT NULL DEFAULT 0.00,
                                is_active TINYINT(1) NOT NULL DEFAULT 1,
                                created_at DATETIME,
                                updated_at DATETIME,
                                UNIQUE KEY uq_supply_supplier_quote (supply_id, supplier_id),
                                CONSTRAINT fk_sq_supply FOREIGN KEY (supply_id) REFERENCES supply(id),
                                CONSTRAINT fk_sq_supplier FOREIGN KEY (supplier_id) REFERENCES supplier(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                        """))
                else:
                    # For non-mysql dev DBs, let SQLAlchemy create it.
                    db.create_all()
                log.info('Created supply_quote table (schema patch).')

            # 2) Add procurement_item.supplier_id column if missing
            if 'procurement_item' in tables:
                cols = {c['name'] for c in insp.get_columns('procurement_item')}
                if 'supplier_id' not in cols:
                    if dialect == 'mysql':
                        with db.engine.begin() as conn:
                            conn.execute(text('ALTER TABLE procurement_item ADD COLUMN supplier_id INT NULL'))
                        try:
                            with db.engine.begin() as conn:
                                conn.execute(text(
                                    'ALTER TABLE procurement_item ADD CONSTRAINT fk_pi_supplier '
                                    'FOREIGN KEY (supplier_id) REFERENCES supplier(id)'
                                ))
                        except Exception as fk_err:
                            log.warning('procurement_item.supplier_id FK skipped: %s', fk_err)
                    else:
                        with db.engine.begin() as conn:
                            conn.execute(text('ALTER TABLE procurement_item ADD COLUMN supplier_id INTEGER'))
                    log.info('Added procurement_item.supplier_id (schema patch).')

            # 3) Backfill a default quote from legacy Supply fields
            try:
                from app.models import Supply, SupplyQuote

                supplies = Supply.query.filter(Supply.supplier_id.isnot(None)).all()
                for s in supplies:
                    exists = SupplyQuote.query.filter_by(supply_id=s.id, supplier_id=s.supplier_id).first()
                    if not exists:
                        db.session.add(SupplyQuote(
                            supply_id=s.id,
                            supplier_id=s.supplier_id,
                            unit_price=s.unit_price,
                            is_active=True
                        ))
                db.session.commit()
            except Exception as backfill_err:
                db.session.rollback()
                log.warning('Backfill supply_quote skipped: %s', backfill_err)
        except Exception as e:
            log.warning('Schema patch supply_quote failed: %s', e)


def _ensure_supply_image_url_column(app):
    """Add supply.image_url column for product images (URL-based, simplest for demos)."""
    with app.app_context():
        try:
            from sqlalchemy import inspect, text

            insp = inspect(db.engine)
            if 'supply' not in insp.get_table_names():
                return
            cols = {c['name'] for c in insp.get_columns('supply')}
            if 'image_url' in cols:
                return

            dialect = db.engine.dialect.name
            with db.engine.begin() as conn:
                if dialect == 'mysql':
                    conn.execute(text('ALTER TABLE supply ADD COLUMN image_url VARCHAR(512) NULL'))
                else:
                    conn.execute(text('ALTER TABLE supply ADD COLUMN image_url VARCHAR(512)'))
            log.info('Added supply.image_url (schema patch).')
        except Exception as e:
            log.warning('Schema patch supply.image_url failed: %s', e)

def _ensure_supplier_user_schema(app):
    """
    Ensure schema for supplier login accounts:
    - user.supplier_id
    - supply_quote.image_url
    Note: Updating MySQL ENUM for user.role is environment-specific; for demos you can still
    set role via SQL if needed, but the UI expects 'supplier' to exist.
    """
    with app.app_context():
        try:
            from sqlalchemy import inspect, text
            insp = inspect(db.engine)
            dialect = db.engine.dialect.name

            if 'user' in insp.get_table_names():
                ucols = {c['name'] for c in insp.get_columns('user')}
                # Expand ENUM user.role to include 'supplier' if needed (MySQL only).
                if dialect == 'mysql' and 'role' in ucols:
                    try:
                        with db.engine.begin() as conn:
                            conn.execute(text(
                                "ALTER TABLE user MODIFY role "
                                "ENUM('employee','dept_manager','warehouse','purchaser','supplier','admin','super_admin') "
                                "NOT NULL DEFAULT 'employee'"
                            ))
                    except Exception as enum_err:
                        log.warning('user.role ENUM patch skipped: %s', enum_err)
                if 'supplier_id' not in ucols:
                    with db.engine.begin() as conn:
                        if dialect == 'mysql':
                            conn.execute(text('ALTER TABLE user ADD COLUMN supplier_id INT NULL'))
                        else:
                            conn.execute(text('ALTER TABLE user ADD COLUMN supplier_id INTEGER'))
                    try:
                        with db.engine.begin() as conn:
                            conn.execute(text(
                                'ALTER TABLE user ADD CONSTRAINT fk_user_supplier '
                                'FOREIGN KEY (supplier_id) REFERENCES supplier(id)'
                            ))
                    except Exception as fk_err:
                        log.warning('user.supplier_id FK skipped: %s', fk_err)
                    log.info('Added user.supplier_id (schema patch).')

            if 'supply_quote' in insp.get_table_names():
                qcols = {c['name'] for c in insp.get_columns('supply_quote')}
                if 'image_url' not in qcols:
                    with db.engine.begin() as conn:
                        if dialect == 'mysql':
                            conn.execute(text('ALTER TABLE supply_quote ADD COLUMN image_url VARCHAR(512) NULL'))
                        else:
                            conn.execute(text('ALTER TABLE supply_quote ADD COLUMN image_url VARCHAR(512)'))
                    log.info('Added supply_quote.image_url (schema patch).')
        except Exception as e:
            log.warning('Schema patch supplier user failed: %s', e)

def _ensure_supplier_product_request_table(app):
    """Create supplier_product_request table if missing (supplier listing workflow)."""
    with app.app_context():
        try:
            from sqlalchemy import inspect, text
            insp = inspect(db.engine)
            dialect = db.engine.dialect.name
            if 'supplier_product_request' in insp.get_table_names():
                return

            if dialect == 'mysql':
                with db.engine.begin() as conn:
                    conn.execute(text("""
                        CREATE TABLE IF NOT EXISTS supplier_product_request (
                            id INT AUTO_INCREMENT PRIMARY KEY,
                            supplier_id INT NOT NULL,
                            name VARCHAR(100) NOT NULL,
                            unit VARCHAR(20) NOT NULL DEFAULT 'piece',
                            category_id INT NULL,
                            description VARCHAR(255) NULL,
                            unit_price DECIMAL(10,2) NOT NULL DEFAULT 0.00,
                            image_url VARCHAR(512) NULL,
                            remarks TEXT NULL,
                            status ENUM('pending','approved','rejected') NOT NULL DEFAULT 'pending',
                            admin_comment TEXT NULL,
                            created_at DATETIME NULL,
                            updated_at DATETIME NULL,
                            CONSTRAINT fk_spr_supplier FOREIGN KEY (supplier_id) REFERENCES supplier(id),
                            CONSTRAINT fk_spr_category FOREIGN KEY (category_id) REFERENCES category(id)
                        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                    """))
            else:
                db.create_all()

            log.info('Created supplier_product_request table (schema patch).')
        except Exception as e:
            log.warning('Schema patch supplier_product_request failed: %s', e)


def _ensure_supply_feedback_table(app):
    """Create supply_feedback table if missing (product feedback from employees)."""
    with app.app_context():
        try:
            from sqlalchemy import inspect, text

            insp = inspect(db.engine)
            dialect = db.engine.dialect.name
            if 'supply_feedback' in insp.get_table_names():
                return

            if dialect == 'mysql':
                with db.engine.begin() as conn:
                    conn.execute(text("""
                        CREATE TABLE IF NOT EXISTS supply_feedback (
                            id INT AUTO_INCREMENT PRIMARY KEY,
                            supply_id INT NOT NULL,
                            user_id INT NOT NULL,
                            rating INT NULL,
                            comment TEXT NOT NULL,
                            created_at DATETIME NULL,
                            CONSTRAINT fk_sf_supply FOREIGN KEY (supply_id) REFERENCES supply(id),
                            CONSTRAINT fk_sf_user FOREIGN KEY (user_id) REFERENCES user(id)
                        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                    """))
            else:
                db.create_all()

            log.info('Created supply_feedback table (schema patch).')
        except Exception as e:
            log.warning('Schema patch supply_feedback failed: %s', e)


def _ensure_procurement_fulfillment_tables(app):
    """Shipment tracking + warehouse receipt tables for post-approval PR workflow."""
    with app.app_context():
        try:
            from sqlalchemy import inspect, text

            dialect = db.engine.dialect.name

            def _tables():
                return set(inspect(db.engine).get_table_names())

            if 'procurement_shipment' not in _tables():
                if dialect == 'mysql':
                    with db.engine.begin() as conn:
                        conn.execute(text("""
                            CREATE TABLE IF NOT EXISTS procurement_shipment (
                                id INT AUTO_INCREMENT PRIMARY KEY,
                                request_id INT NOT NULL,
                                tracking_no VARCHAR(120) NOT NULL,
                                carrier_name VARCHAR(100),
                                notes VARCHAR(500),
                                registered_by_id INT NOT NULL,
                                created_at DATETIME,
                                INDEX idx_ps_tracking (tracking_no),
                                CONSTRAINT fk_ps_req FOREIGN KEY (request_id) REFERENCES procurement_request(id),
                                CONSTRAINT fk_ps_user FOREIGN KEY (registered_by_id) REFERENCES user(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                        """))
                else:
                    db.create_all()
                log.info('Created procurement_shipment (schema patch).')

            if 'procurement_receipt' not in _tables():
                if dialect == 'mysql':
                    with db.engine.begin() as conn:
                        conn.execute(text("""
                            CREATE TABLE IF NOT EXISTS procurement_receipt (
                                id INT AUTO_INCREMENT PRIMARY KEY,
                                request_id INT NOT NULL,
                                shipment_id INT NULL,
                                inspector_id INT NOT NULL,
                                overall_remarks TEXT,
                                created_at DATETIME,
                                CONSTRAINT fk_prev_req FOREIGN KEY (request_id) REFERENCES procurement_request(id),
                                CONSTRAINT fk_prev_ship FOREIGN KEY (shipment_id) REFERENCES procurement_shipment(id),
                                CONSTRAINT fk_prev_user FOREIGN KEY (inspector_id) REFERENCES user(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                        """))
                else:
                    db.create_all()
                log.info('Created procurement_receipt (schema patch).')

            if 'procurement_receipt_line' not in _tables():
                if dialect == 'mysql':
                    with db.engine.begin() as conn:
                        conn.execute(text("""
                            CREATE TABLE IF NOT EXISTS procurement_receipt_line (
                                id INT AUTO_INCREMENT PRIMARY KEY,
                                receipt_id INT NOT NULL,
                                procurement_item_id INT NOT NULL,
                                quantity_received INT NOT NULL DEFAULT 0,
                                quality_status VARCHAR(20) NOT NULL,
                                discrepancy_note VARCHAR(500),
                                CONSTRAINT fk_prl_r FOREIGN KEY (receipt_id) REFERENCES procurement_receipt(id) ON DELETE CASCADE,
                                CONSTRAINT fk_prl_pi FOREIGN KEY (procurement_item_id) REFERENCES procurement_item(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                        """))
                else:
                    db.create_all()
                log.info('Created procurement_receipt_line (schema patch).')
        except Exception as e:
            log.warning('Schema patch procurement fulfillment failed: %s', e)


def _ensure_procurement_stock_issue_columns(app):
    """partial_fulfillment on request; quantity_issued_from_stock on line items."""
    with app.app_context():
        try:
            from sqlalchemy import inspect, text

            dialect = db.engine.dialect.name
            insp = inspect(db.engine)
            if 'procurement_request' in insp.get_table_names():
                rcols = {c['name'] for c in insp.get_columns('procurement_request')}
                if 'partial_fulfillment' not in rcols:
                    with db.engine.begin() as conn:
                        if dialect == 'mysql':
                            conn.execute(text(
                                'ALTER TABLE procurement_request ADD COLUMN partial_fulfillment TINYINT(1) NOT NULL DEFAULT 0'
                            ))
                        else:
                            conn.execute(text(
                                'ALTER TABLE procurement_request ADD COLUMN partial_fulfillment BOOLEAN NOT NULL DEFAULT 0'
                            ))
                    log.info('Added procurement_request.partial_fulfillment (schema patch).')

            if 'procurement_item' in insp.get_table_names():
                icols = {c['name'] for c in insp.get_columns('procurement_item')}
                if 'quantity_issued_from_stock' not in icols:
                    with db.engine.begin() as conn:
                        if dialect == 'mysql':
                            conn.execute(text(
                                'ALTER TABLE procurement_item ADD COLUMN quantity_issued_from_stock INT NOT NULL DEFAULT 0'
                            ))
                        else:
                            conn.execute(text(
                                'ALTER TABLE procurement_item ADD COLUMN quantity_issued_from_stock INTEGER NOT NULL DEFAULT 0'
                            ))
                    log.info('Added procurement_item.quantity_issued_from_stock (schema patch).')
        except Exception as e:
            log.warning('Schema patch procurement stock issue columns failed: %s', e)


def _ensure_warehouse_workflow_v2(app):
    """Shortfall table; supply_feedback damage columns."""
    with app.app_context():
        try:
            from sqlalchemy import inspect, text

            dialect = db.engine.dialect.name
            insp = inspect(db.engine)
            tables = set(insp.get_table_names())

            if 'procurement_request_shortfall' not in tables:
                if dialect == 'mysql':
                    with db.engine.begin() as conn:
                        conn.execute(text("""
                            CREATE TABLE IF NOT EXISTS procurement_request_shortfall (
                                id INT AUTO_INCREMENT PRIMARY KEY,
                                request_id INT NOT NULL,
                                procurement_item_id INT NOT NULL,
                                quantity_owed INT NOT NULL,
                                resolved TINYINT(1) NOT NULL DEFAULT 0,
                                resolved_at DATETIME NULL,
                                created_at DATETIME NULL,
                                CONSTRAINT fk_prs_req FOREIGN KEY (request_id) REFERENCES procurement_request(id),
                                CONSTRAINT fk_prs_pi FOREIGN KEY (procurement_item_id) REFERENCES procurement_item(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                        """))
                else:
                    db.create_all()
                log.info('Created procurement_request_shortfall (schema patch).')
                insp = inspect(db.engine)

            if 'supply_feedback' in insp.get_table_names():
                fcols = {c['name'] for c in insp.get_columns('supply_feedback')}
                with db.engine.begin() as conn:
                    if 'damage_quantity_claimed' not in fcols:
                        if dialect == 'mysql':
                            conn.execute(text(
                                'ALTER TABLE supply_feedback ADD COLUMN damage_quantity_claimed INT NULL'
                            ))
                        else:
                            conn.execute(text(
                                'ALTER TABLE supply_feedback ADD COLUMN damage_quantity_claimed INTEGER'
                            ))
                        log.info('Added supply_feedback.damage_quantity_claimed')
                    if 'damage_quantity_deducted' not in fcols:
                        if dialect == 'mysql':
                            conn.execute(text(
                                'ALTER TABLE supply_feedback ADD COLUMN damage_quantity_deducted INT NOT NULL DEFAULT 0'
                            ))
                        else:
                            conn.execute(text(
                                'ALTER TABLE supply_feedback ADD COLUMN damage_quantity_deducted INTEGER NOT NULL DEFAULT 0'
                            ))
                        log.info('Added supply_feedback.damage_quantity_deducted')
                    if 'damage_handled_by_id' not in fcols:
                        if dialect == 'mysql':
                            conn.execute(text(
                                'ALTER TABLE supply_feedback ADD COLUMN damage_handled_by_id INT NULL'
                            ))
                        else:
                            conn.execute(text(
                                'ALTER TABLE supply_feedback ADD COLUMN damage_handled_by_id INTEGER'
                            ))
                        log.info('Added supply_feedback.damage_handled_by_id')
                    if 'damage_handled_at' not in fcols:
                        if dialect == 'mysql':
                            conn.execute(text(
                                'ALTER TABLE supply_feedback ADD COLUMN damage_handled_at DATETIME NULL'
                            ))
                        else:
                            conn.execute(text(
                                'ALTER TABLE supply_feedback ADD COLUMN damage_handled_at DATETIME'
                            ))
                        log.info('Added supply_feedback.damage_handled_at')
        except Exception as e:
            log.warning('Schema patch warehouse workflow v2 failed: %s', e)


def _ensure_restock_request_tables(app):
    """Approval-gated restock requests (warehouse -> admin -> purchaser)."""
    with app.app_context():
        try:
            from sqlalchemy import inspect, text

            dialect = db.engine.dialect.name
            insp = inspect(db.engine)
            tables = set(insp.get_table_names())

            if 'restock_request' not in tables:
                if dialect == 'mysql':
                    with db.engine.begin() as conn:
                        conn.execute(text("""
                            CREATE TABLE IF NOT EXISTS restock_request (
                                id INT AUTO_INCREMENT PRIMARY KEY,
                                request_no VARCHAR(50) NOT NULL UNIQUE,
                                requester_id INT NOT NULL,
                                status ENUM('submitted','approved','rejected','converted') NOT NULL DEFAULT 'submitted',
                                remarks TEXT NULL,
                                approved_by_id INT NULL,
                                approved_at DATETIME NULL,
                                rejected_by_id INT NULL,
                                rejected_at DATETIME NULL,
                                admin_comment TEXT NULL,
                                procurement_plan_id INT NULL,
                                created_at DATETIME NULL,
                                updated_at DATETIME NULL,
                                CONSTRAINT fk_rr_requester FOREIGN KEY (requester_id) REFERENCES user(id),
                                CONSTRAINT fk_rr_approver FOREIGN KEY (approved_by_id) REFERENCES user(id),
                                CONSTRAINT fk_rr_rejector FOREIGN KEY (rejected_by_id) REFERENCES user(id),
                                CONSTRAINT fk_rr_plan FOREIGN KEY (procurement_plan_id) REFERENCES procurement_plan(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                        """))
                else:
                    db.create_all()
                log.info('Created restock_request (schema patch).')
                insp = inspect(db.engine)
                tables = set(insp.get_table_names())

            if 'restock_request_item' not in tables:
                if dialect == 'mysql':
                    with db.engine.begin() as conn:
                        conn.execute(text("""
                            CREATE TABLE IF NOT EXISTS restock_request_item (
                                id INT AUTO_INCREMENT PRIMARY KEY,
                                request_id INT NOT NULL,
                                supply_id INT NOT NULL,
                                suggested_quantity INT NULL,
                                quantity INT NOT NULL,
                                reason VARCHAR(255) NULL,
                                created_at DATETIME NULL,
                                CONSTRAINT fk_rri_req FOREIGN KEY (request_id) REFERENCES restock_request(id),
                                CONSTRAINT fk_rri_supply FOREIGN KEY (supply_id) REFERENCES supply(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                        """))
                else:
                    db.create_all()
                log.info('Created restock_request_item (schema patch).')
        except Exception as e:
            log.warning('Schema patch restock requests failed: %s', e)


def _ensure_purchase_order_tables(app):
    """Purchase orders (purchaser -> supplier -> warehouse receipt)."""
    with app.app_context():
        try:
            from sqlalchemy import inspect, text

            dialect = db.engine.dialect.name
            insp = inspect(db.engine)
            tables = set(insp.get_table_names())

            if 'purchase_order' not in tables:
                if dialect == 'mysql':
                    with db.engine.begin() as conn:
                        conn.execute(text("""
                            CREATE TABLE IF NOT EXISTS purchase_order (
                                id INT AUTO_INCREMENT PRIMARY KEY,
                                order_no VARCHAR(50) NOT NULL UNIQUE,
                                plan_id INT NOT NULL,
                                supplier_id INT NOT NULL,
                                status ENUM(
                                    'submitted',
                                    'pay_proof_uploaded',
                                    'payment_confirmed',
                                    'shipped',
                                    'received',
                                    'stocked_in',
                                    'cancelled'
                                ) NOT NULL DEFAULT 'submitted',
                                pay_proof_url VARCHAR(1024) NULL,
                                pay_comment TEXT NULL,
                                tracking_no VARCHAR(100) NULL,
                                carrier_name VARCHAR(100) NULL,
                                created_by_id INT NOT NULL,
                                payment_confirmed_by_id INT NULL,
                                shipped_by_id INT NULL,
                                received_by_id INT NULL,
                                payment_confirmed_at DATETIME NULL,
                                shipped_at DATETIME NULL,
                                received_at DATETIME NULL,
                                stocked_in_at DATETIME NULL,
                                created_at DATETIME NULL,
                                updated_at DATETIME NULL,
                                CONSTRAINT fk_po_plan FOREIGN KEY (plan_id) REFERENCES procurement_plan(id),
                                CONSTRAINT fk_po_supplier FOREIGN KEY (supplier_id) REFERENCES supplier(id),
                                CONSTRAINT fk_po_created_by FOREIGN KEY (created_by_id) REFERENCES user(id),
                                CONSTRAINT fk_po_pay_confirmer FOREIGN KEY (payment_confirmed_by_id) REFERENCES user(id),
                                CONSTRAINT fk_po_shipper FOREIGN KEY (shipped_by_id) REFERENCES user(id),
                                CONSTRAINT fk_po_receiver FOREIGN KEY (received_by_id) REFERENCES user(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                        """))
                        conn.execute(text("CREATE INDEX idx_po_status ON purchase_order(status)"))
                        conn.execute(text("CREATE INDEX idx_po_supplier ON purchase_order(supplier_id)"))
                        conn.execute(text("CREATE INDEX idx_po_plan ON purchase_order(plan_id)"))
                else:
                    db.create_all()
                log.info('Created purchase_order (schema patch).')
                insp = inspect(db.engine)
                tables = set(insp.get_table_names())

            if 'purchase_order_item' not in tables:
                if dialect == 'mysql':
                    with db.engine.begin() as conn:
                        conn.execute(text("""
                            CREATE TABLE IF NOT EXISTS purchase_order_item (
                                id INT AUTO_INCREMENT PRIMARY KEY,
                                order_id INT NOT NULL,
                                plan_item_id INT NULL,
                                supply_id INT NOT NULL,
                                quantity INT NOT NULL,
                                unit_price DECIMAL(10,2) NOT NULL DEFAULT 0.00,
                                subtotal DECIMAL(12,2) NOT NULL DEFAULT 0.00,
                                received_quantity INT NOT NULL DEFAULT 0,
                                remarks VARCHAR(255) NULL,
                                created_at DATETIME NULL,
                                CONSTRAINT fk_poi_order FOREIGN KEY (order_id) REFERENCES purchase_order(id),
                                CONSTRAINT fk_poi_plan_item FOREIGN KEY (plan_item_id) REFERENCES procurement_plan_item(id),
                                CONSTRAINT fk_poi_supply FOREIGN KEY (supply_id) REFERENCES supply(id)
                            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                        """))
                        conn.execute(text("CREATE INDEX idx_poi_order ON purchase_order_item(order_id)"))
                else:
                    db.create_all()
                log.info('Created purchase_order_item (schema patch).')
        except Exception as e:
            log.warning('Schema patch purchase orders failed: %s', e)


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize extensions
    db.init_app(app)
    jwt.init_app(app)
    CORS(app, supports_credentials=True)

    # Initialize Redis
    global redis_client
    redis_client = redis.from_url(app.config['REDIS_URL'])

    # Register blueprints
    from app.api import auth_bp, user_bp, supply_bp, procurement_bp, inventory_bp, admin_bp, restock_bp, purchase_bp, upload_bp
    from app.api.reports import reports_bp
    from app.api.notification import notification_bp
    from app.api.procurement_plan import plan_bp
    from app.api.stocktake import stocktake_bp

    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(user_bp, url_prefix='/api/user')
    app.register_blueprint(supply_bp, url_prefix='/api/supply')
    app.register_blueprint(procurement_bp, url_prefix='/api/procurement')
    app.register_blueprint(inventory_bp, url_prefix='/api/inventory')
    app.register_blueprint(admin_bp, url_prefix='/api/admin')
    app.register_blueprint(restock_bp, url_prefix='/api/restock')
    app.register_blueprint(purchase_bp, url_prefix='/api/purchase')
    app.register_blueprint(upload_bp, url_prefix='/api/upload')
    app.register_blueprint(reports_bp, url_prefix='/api/reports')
    app.register_blueprint(notification_bp, url_prefix='/api/notifications')
    app.register_blueprint(plan_bp, url_prefix='/api/plans')
    app.register_blueprint(stocktake_bp, url_prefix='/api/stocktake')

    _ensure_supplier_created_by_column(app)
    _ensure_supplier_payment_qr_column(app)
    _ensure_supplier_category_schema(app)
    _ensure_supply_feedback_link_columns(app)
    _ensure_audit_log_schema(app)
    _ensure_supply_quote_schema(app)
    _ensure_supply_image_url_column(app)
    _ensure_supplier_user_schema(app)
    _ensure_supplier_product_request_table(app)
    _ensure_supply_feedback_table(app)
    _ensure_procurement_fulfillment_tables(app)
    _ensure_procurement_stock_issue_columns(app)
    _ensure_warehouse_workflow_v2(app)
    _ensure_restock_request_tables(app)
    _ensure_purchase_order_tables(app)

    return app