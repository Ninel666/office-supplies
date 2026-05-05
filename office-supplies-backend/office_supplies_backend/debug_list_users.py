from app import create_app
from app.models import User, Supplier


def main():
    app = create_app()
    with app.app_context():
        print('--- last users ---')
        rows = User.query.order_by(User.id.desc()).limit(20).all()
        for u in rows:
            print(u.id, u.username, u.email, u.role, u.is_active, u.supplier_id)

        print('--- last supplier users ---')
        srows = User.query.filter(User.role == 'supplier').order_by(User.id.desc()).limit(10).all()
        for u in srows:
            sup = Supplier.query.get(int(u.supplier_id)) if u.supplier_id else None
            print(u.id, u.username, u.email, u.is_active, 'supplier_company=', sup.name if sup else None)


if __name__ == '__main__':
    main()

