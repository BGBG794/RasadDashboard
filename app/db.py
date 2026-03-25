import os
import psycopg2
import psycopg2.extras
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.abspath(os.path.dirname(__file__)), '..', '.env'))

DATABASE_URL = ''.join(os.environ.get('DATABASE_URL', '').split())
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL not set")


def get_conn():
    return psycopg2.connect(DATABASE_URL)


def query(sql, params=None):
    conn = get_conn()
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(sql, params or ())
        rows = cur.fetchall()
        columns = [desc[0] for desc in cur.description] if cur.description else []
        return {'columns': columns, 'rows': [dict(r) for r in rows]}
    finally:
        conn.close()


def query_df(sql, params=None):
    """Return query results as list of dicts (lightweight, no pandas needed)."""
    return query(sql, params)['rows']
