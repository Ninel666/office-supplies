"""
In-app Notification API
"""
from flask import request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from flask import Blueprint
from app import db
from app.models import Notification, User

notification_bp = Blueprint('notification', __name__)


def send_notification(user_id: int, title: str, content: str,
                      ntype: str = 'system', related_id: int = None):
    """
    Helper: create a notification for a specific user.
    Caller is responsible for db.session.commit().
    """
    notif = Notification(
        user_id=user_id,
        title=title,
        content=content,
        type=ntype,
        related_id=related_id
    )
    db.session.add(notif)


def send_notification_to_role(role: str, title: str, content: str,
                               ntype: str = 'system', related_id: int = None):
    """Helper: broadcast a notification to all active users with a given role."""
    users = User.query.filter_by(role=role, is_active=True).all()
    for user in users:
        send_notification(user.id, title, content, ntype, related_id)


# ==================== Routes ====================

@notification_bp.route('', methods=['GET'])
@jwt_required()
def get_notifications():
    """Get notification list for the current user"""
    current_user_id = get_jwt_identity()
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    is_read = request.args.get('is_read', type=lambda v: v.lower() == 'true')

    query = Notification.query.filter_by(user_id=current_user_id)
    if is_read is not None:
        query = query.filter_by(is_read=is_read)

    pagination = query.order_by(Notification.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return jsonify({
        'code': 200, 'message': 'Success',
        'data': {
            'list': [n.to_dict() for n in pagination.items],
            'total': pagination.total,
            'unread': Notification.query.filter_by(user_id=current_user_id, is_read=False).count()
        }
    })


@notification_bp.route('/unread-count', methods=['GET'])
@jwt_required()
def unread_count():
    """Get unread notification count for the navbar badge"""
    try:
        current_user_id = get_jwt_identity()
        count = Notification.query.filter_by(user_id=current_user_id, is_read=False).count()
        return jsonify({'code': 200, 'message': 'Success', 'data': {'count': count}})
    except Exception as e:
        # Return the actual error in dev so the frontend can show a meaningful message.
        return jsonify({'code': 500, 'message': f'Unread count failed: {str(e)}'}), 500


@notification_bp.route('/<int:notif_id>/read', methods=['POST'])
@jwt_required()
def mark_read(notif_id):
    """Mark a single notification as read"""
    current_user_id = get_jwt_identity()
    notif = Notification.query.filter_by(id=notif_id, user_id=current_user_id).first()
    if not notif:
        return jsonify({'code': 404, 'message': 'Notification not found'}), 404
    notif.is_read = True
    db.session.commit()
    return jsonify({'code': 200, 'message': 'Marked as read'})


@notification_bp.route('/read-all', methods=['POST'])
@jwt_required()
def mark_all_read():
    """Mark all notifications as read"""
    current_user_id = get_jwt_identity()
    Notification.query.filter_by(user_id=current_user_id, is_read=False).update({'is_read': True})
    db.session.commit()
    return jsonify({'code': 200, 'message': 'All marked as read'})