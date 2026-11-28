import os
import sqlite3

def _load_dotenv():
    env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

_load_dotenv()

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
SQLITE_PATH = os.environ.get("EDUFLUJO_DB", os.path.join(os.path.dirname(__file__), "..", "database", "eduflujo360.db"))


def is_postgres():
    return DATABASE_URL.startswith(("postgres://", "postgresql://"))


def get_db_connection():
    if is_postgres():
        import psycopg2
        from psycopg2.extras import RealDictCursor
        conn = psycopg2.connect(DATABASE_URL)
        return conn, "postgres", RealDictCursor
    os.makedirs(os.path.dirname(SQLITE_PATH), exist_ok=True)
    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn, "sqlite", None


def adapt_sql(sql: str, db_kind: str) -> str:
    if db_kind == "postgres":
        return sql.replace("?", "%s")
    return sql
