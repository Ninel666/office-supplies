"""
API Blueprint Registration
"""
from flask import Blueprint

# Core blueprints
auth_bp = Blueprint('auth', __name__)
user_bp = Blueprint('user', __name__)
supply_bp = Blueprint('supply', __name__)
procurement_bp = Blueprint('procurement', __name__)
inventory_bp = Blueprint('inventory', __name__)
admin_bp = Blueprint('admin', __name__)
restock_bp = Blueprint('restock', __name__)
purchase_bp = Blueprint('purchase', __name__)
upload_bp = Blueprint('upload', __name__)

# Import routes (must come after blueprint creation)
from app.api import auth, user, supply, procurement, inventory, admin, restock, purchase_order, upload