"""
Application Entry Point
Run: python run.py
"""
from app import create_app, db
from app.models import (
    User, Department, Category, Supplier, Supply,
    ApprovalFlow, ProcurementRequest, ProcurementItem,
    ApprovalHistory, StockTransaction, StockAlert
)

app = create_app()


@app.shell_context_processor
def make_shell_context():
    """Flask shell context for debugging"""
    return {
        'db': db,
        'User': User,
        'Department': Department,
        'Category': Category,
        'Supplier': Supplier,
        'Supply': Supply,
        'ApprovalFlow': ApprovalFlow,
        'ProcurementRequest': ProcurementRequest
    }


@app.cli.command('init-db')
def init_db():
    """Initialize database tables"""
    db.create_all()
    print('Database tables created successfully!')


@app.cli.command('migrate-supplier-created-by')
def migrate_supplier_created_by():
    """Add supplier.created_by_id if missing (existing DBs created before this column)."""
    from sqlalchemy import inspect, text
    insp = inspect(db.engine)
    cols = [c['name'] for c in insp.get_columns('supplier')]
    if 'created_by_id' in cols:
        print('supplier.created_by_id already exists.')
        return
    dialect = db.engine.dialect.name
    with db.engine.begin() as conn:
        if dialect == 'mysql':
            conn.execute(text('ALTER TABLE supplier ADD COLUMN created_by_id INT NULL'))
            conn.execute(text(
                'ALTER TABLE supplier ADD CONSTRAINT fk_supplier_created_by '
                'FOREIGN KEY (created_by_id) REFERENCES user(id)'
            ))
        else:
            conn.execute(text('ALTER TABLE supplier ADD COLUMN created_by_id INTEGER'))
    print('Added supplier.created_by_id. Restart the app if needed.')


@app.cli.command('init-data')
def init_data():
    """Initialize base data"""
    # Create departments
    departments = ['Technology', 'Marketing', 'Finance', 'Administration', 'Human Resources']
    for name in departments:
        if not Department.query.filter_by(name=name).first():
            db.session.add(Department(name=name))
    
    # Create categories (supply categories)
    categories = [
        'Office Stationery',
        'Computer Supplies',
        'Cleaning Supplies',
        'Office Equipment',
        'Others',
        # Demo categories for non-stationery suppliers (food / water, etc.)
        'Food',
        'Drinking Water',
    ]
    for name in categories:
        if not Category.query.filter_by(name=name).first():
            db.session.add(Category(name=name))

    db.session.commit()

    # Seed some demo supplies so supplier portal isn't "all stationery".
    def _cat_id(cat_name: str):
        c = Category.query.filter_by(name=cat_name).first()
        return c.id if c else None

    demo_supplies = [
        # Stationery
        {'name': 'A4 Copy Paper', 'category': 'Office Stationery', 'unit': 'pack', 'unit_price': 25.00},
        {'name': 'Ballpoint Pen', 'category': 'Office Stationery', 'unit': 'piece', 'unit_price': 2.50},
        # Food / water
        {'name': 'Bottled Water 500ml', 'category': 'Drinking Water', 'unit': 'bottle', 'unit_price': 1.50},
        {'name': 'Instant Noodles', 'category': 'Food', 'unit': 'cup', 'unit_price': 3.00},
        {'name': 'Biscuits', 'category': 'Food', 'unit': 'pack', 'unit_price': 4.50},
    ]
    for s in demo_supplies:
        if Supply.query.filter_by(name=s['name']).first():
            continue
        cid = _cat_id(s['category'])
        db.session.add(Supply(
            name=s['name'],
            category_id=cid,
            unit=s.get('unit') or 'piece',
            unit_price=s.get('unit_price') or 0,
            stock_quantity=0,
            min_stock_level=0,
            max_stock_level=None,
            is_active=True,
        ))
    
    # Create approval flow (state machine configuration)
    flows = [
        {'level': 0, 'level_name': 'Submitted', 'next_level': 10, 'required_role': 'employee'},
        {'level': 10, 'level_name': 'Department Review', 'next_level': 20, 'required_role': 'dept_manager'},
        {'level': 20, 'level_name': 'Admin Review', 'next_level': 30, 'required_role': 'admin'},
        {'level': 30, 'level_name': 'Completed', 'next_level': None, 'required_role': 'admin'},
    ]
    for flow_data in flows:
        if not ApprovalFlow.query.filter_by(level=flow_data['level']).first():
            db.session.add(ApprovalFlow(**flow_data))
    
    # Create super admin
    if not User.query.filter_by(username='admin').first():
        admin = User(
            username='admin',
            email='admin@company.com',
            real_name='System Admin',
            role='super_admin'
        )
        admin.set_password('admin123')
        db.session.add(admin)
    
    db.session.commit()
    print('Base data initialized successfully!')
    print('Default admin account: admin / admin123')


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
