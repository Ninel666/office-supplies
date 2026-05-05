import json

from flask import request
from flask_jwt_extended import get_jwt_identity

from app import db
from app.models import AuditLog, User
from app.utils.roles import role_str


def audit_log(action: str, entity_type: str = None, entity_id: int = None, detail: dict | None = None):
    """Write an audit log entry. Best-effort (never raises)."""
    try:
        actor_user_id = None
        actor_role = None
        try:
            ident = get_jwt_identity()
            if ident is not None:
                actor_user_id = int(ident)
                u = User.query.get(actor_user_id)
                actor_role = role_str(u.role) if u else None
        except Exception:
            pass

        ip = request.headers.get('X-Forwarded-For', '').split(',')[0].strip() or request.remote_addr
        ua = request.headers.get('User-Agent')
        detail_json = json.dumps(detail, ensure_ascii=False) if detail else None

        row = AuditLog(
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            detail_json=detail_json,
            ip=ip,
            user_agent=ua[:255] if ua else None,
        )
        db.session.add(row)
        db.session.commit()
    except Exception:
        try:
            db.session.rollback()
        except Exception:
            pass

