"""Normalize User.role for comparisons (SQLAlchemy may return str or Python Enum)."""


def role_str(role):
    """Return role as a lowercase string (MySQL/SQLAlchemy may return mixed-case enum names)."""
    if role is None:
        return ''
    if isinstance(role, str):
        s = role
    else:
        val = getattr(role, 'value', None)
        if val is not None:
            s = str(val)
        else:
            s = str(role)
    s = s.strip()
    return s.lower() if s else ''
