import os
import json
from decimal import Decimal
from datetime import date, datetime
from flask import Flask, render_template, jsonify, request, redirect, url_for, session
from dotenv import load_dotenv
from app.db import query, query_df
from app.auth import login_required, get_current_user, login_user, logout_user
from app.views import (
    v1_executive_pulse, v2_financial, v3_product_performance,
    v4_balance_sheet, v5_cash_flow, v6_fixed_assets,
)

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

load_dotenv(os.path.join(BASE_DIR, '.env'))

app = Flask(__name__,
            template_folder=os.path.join(BASE_DIR, 'templates'),
            static_folder=os.path.join(BASE_DIR, 'static'))
app.secret_key = os.environ.get('SECRET_KEY', 'dev')


class DecimalEncoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, Decimal):
            return float(o)
        if isinstance(o, (date, datetime)):
            return o.isoformat()
        return super().default(o)


def to_json(data):
    return json.loads(json.dumps(data, cls=DecimalEncoder))


# ============================================================
# Auth Routes
# ============================================================
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '')
        password = request.form.get('password', '')
        success, error = login_user(email, password)
        if success:
            return redirect(url_for('index'))
        return render_template('login.html', error=error)
    return render_template('login.html')


@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('login'))


@app.route('/api/me')
@login_required
def api_me():
    user = get_current_user()
    return jsonify(user)


# ============================================================
# Pages
# ============================================================
@app.route('/')
@login_required
def index():
    return render_template('dashboard.html', active_view='v1')


@app.route('/view/<view_name>')
@login_required
def view(view_name):
    return render_template('dashboard.html', active_view=view_name)


# ============================================================
# API Endpoints
# ============================================================
@app.route('/api/health')
@login_required
def api_health():
    try:
        result = query("SELECT 1 as ok")
        return jsonify({'status': 'ok', 'db': result})
    except Exception as e:
        return jsonify({'status': 'error', 'error': str(e)}), 500


@app.route('/api/v1/pulse')
@login_required
def api_pulse():
    data = v1_executive_pulse()
    return jsonify(to_json(data))


@app.route('/api/v2/financial')
@login_required
def api_financial():
    year = request.args.get('year', type=int)
    data = v2_financial(year=year)
    return jsonify(to_json(data))


@app.route('/api/v3/products')
@login_required
def api_products():
    data = v3_product_performance()
    return jsonify(to_json(data))


@app.route('/api/v4/balance-sheet')
@login_required
def api_balance_sheet():
    data = v4_balance_sheet()
    return jsonify(to_json(data))


@app.route('/api/v5/cashflow')
@login_required
def api_cashflow():
    data = v5_cash_flow()
    return jsonify(to_json(data))


@app.route('/api/v6/assets')
@login_required
def api_assets():
    data = v6_fixed_assets()
    return jsonify(to_json(data))


# ============================================================
# Comments & Users
# ============================================================
@app.route('/api/users')
@login_required
def api_users():
    """List all users for @mention autocomplete."""
    rows = query_df("SELECT id, name, email, role FROM users ORDER BY name")
    return jsonify(to_json(rows))


@app.route('/api/comments', methods=['GET'])
@login_required
def api_comments_get():
    element_id = request.args.get('element', '')
    if not element_id:
        return jsonify([])
    rows = query_df("""
        SELECT c.id, c.element_id, c.content, c.created_at,
               u.id as user_id, u.name as user_name, u.email as user_email
        FROM comments c
        JOIN users u ON u.id = c.user_id
        WHERE c.element_id = %s
        ORDER BY c.created_at DESC
    """, (element_id,))
    return jsonify(to_json(rows))


@app.route('/api/comments', methods=['POST'])
@login_required
def api_comments_post():
    body = request.json or {}
    element_id = body.get('element_id', '').strip()
    content = body.get('content', '').strip()
    if not element_id or not content:
        return jsonify({'error': 'element_id and content required'}), 400
    user = get_current_user()
    from app.db import get_conn
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO comments (user_id, element_id, content) VALUES (%s, %s, %s) RETURNING id, created_at",
            (user['id'], element_id, content)
        )
        row = cur.fetchone()
        conn.commit()
        return jsonify(to_json({'id': row[0], 'created_at': row[1], 'user_name': user['name'], 'user_email': user['email']}))
    finally:
        conn.close()


@app.route('/api/comments/all')
@login_required
def api_comments_counts():
    """Return comment counts per element for badge display."""
    rows = query_df("SELECT element_id, COUNT(*) as cnt FROM comments GROUP BY element_id")
    return jsonify({r['element_id']: r['cnt'] for r in rows})


if __name__ == '__main__':
    app.run(debug=True, port=5001)
