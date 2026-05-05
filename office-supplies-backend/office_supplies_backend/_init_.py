from app import create_app, db
from app.models import User, Department, Category, ApprovalFlow

app = create_app()

with app.app_context():
    db.create_all()

    # Departments
    departments = ['Technology', 'Marketing', 'Finance', 'Administration', 'Human Resources']
    for name in departments:
        if not Department.query.filter_by(name=name).first():
            db.session.add(Department(name=name))
    db.session.flush()

    # Categories
    categories = ['Office Stationery', 'Computer Supplies', 'Cleaning Supplies', 'Office Equipment', 'Others']
    for name in categories:
        if not Category.query.filter_by(name=name).first():
            db.session.add(Category(name=name))

    # Approval flow (state machine)
    flows = [
        {'level': 0,  'level_name': 'Submitted',        'next_level': 10,   'required_role': 'employee'},
        {'level': 10, 'level_name': 'Department Review', 'next_level': 20,   'required_role': 'dept_manager'},
        {'level': 20, 'level_name': 'Admin Review',      'next_level': 30,   'required_role': 'admin'},
        {'level': 30, 'level_name': 'Completed',         'next_level': None, 'required_role': 'admin'},
    ]
    for flow_data in flows:
        if not ApprovalFlow.query.filter_by(level=flow_data['level']).first():
            db.session.add(ApprovalFlow(**flow_data))

    # Get a department for test accounts
    tech_dept = Department.query.filter_by(name='Technology').first()
    admin_dept = Department.query.filter_by(name='Administration').first()

    # Default accounts (one per role for demo purposes)
    default_accounts = [
        {
            'username': 'admin',
            'email': 'admin@company.com',
            'real_name': 'System Admin',
            'role': 'super_admin',
            'password': 'admin123',
            'department_id': admin_dept.id if admin_dept else None
        },
        {
            'username': 'warehouse01',
            'email': 'warehouse@company.com',
            'real_name': 'Warehouse Staff',
            'role': 'warehouse',
            'password': 'warehouse123',
            'department_id': admin_dept.id if admin_dept else None
        },
        {
            'username': 'purchaser01',
            'email': 'purchaser@company.com',
            'real_name': 'Purchaser',
            'role': 'purchaser',
            'password': 'purchaser123',
            'department_id': admin_dept.id if admin_dept else None
        },
        {
            'username': 'manager01',
            'email': 'manager@company.com',
            'real_name': 'Dept Manager',
            'role': 'dept_manager',
            'password': 'manager123',
            'department_id': tech_dept.id if tech_dept else None
        },
        {
            'username': 'employee01',
            'email': 'employee@company.com',
            'real_name': 'Employee One',
            'role': 'employee',
            'password': 'employee123',
            'department_id': tech_dept.id if tech_dept else None
        },
    ]

    for acc in default_accounts:
        if not User.query.filter_by(username=acc['username']).first():
            user = User(
                username=acc['username'],
                email=acc['email'],
                real_name=acc['real_name'],
                role=acc['role'],
                department_id=acc['department_id']
            )
            user.set_password(acc['password'])
            db.session.add(user)

    db.session.commit()

    print('Database initialized successfully!')
    print('')
    print('Default accounts:')
    print('  admin       / admin123       (Super Admin)')
    print('  warehouse01 / warehouse123   (Warehouse Staff)')
    print('  purchaser01 / purchaser123   (Purchaser)')
    print('  manager01   / manager123     (Dept Manager - Technology)')
    print('  employee01  / employee123    (Employee - Technology)')