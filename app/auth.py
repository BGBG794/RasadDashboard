from functools import wraps
from flask import session, redirect, url_for, request
from werkzeug.security import check_password_hash
from app.db import query


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            if request.is_json or request.path.startswith('/api/'):
                from flask import jsonify
                return jsonify({'error': 'Unauthorized'}), 401
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


def get_current_user():
    """Return user dict from session, or None."""
    user_id = session.get('user_id')
    if not user_id:
        return None
    return {
        'id': session.get('user_id'),
        'email': session.get('user_email'),
        'name': session.get('user_name'),
        'role': session.get('user_role'),
        'company_id': session.get('user_company_id'),
    }


def login_user(email, password):
    """Validate credentials and set session. Returns (success, error_message)."""
    rows = query(
        "SELECT id, email, password_hash, name, role, company_id FROM users WHERE email = %s",
        (email,),
    )['rows']

    if not rows:
        return False, 'Invalid email or password'

    user = rows[0]
    if not check_password_hash(user['password_hash'], password):
        return False, 'Invalid email or password'

    session['user_id'] = user['id']
    session['user_email'] = user['email']
    session['user_name'] = user['name']
    session['user_role'] = user.get('role')
    session['user_company_id'] = user.get('company_id')
    return True, None


def logout_user():
    """Clear session."""
    session.clear()
