"""Read-only Neon PostgreSQL connectivity check.

Run from the repository root:
    .\\backend\\.venv\\Scripts\\python.exe backend\\scripts\\test_db_connection.py

This script NEVER prints credentials and NEVER creates or modifies tables.
"""

import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.core.database import get_engine


def main() -> int:
    if not settings.database_url.strip():
        print("FAIL: DATABASE_URL is empty in backend/.env.")
        print("Paste your Neon PostgreSQL connection string into backend/.env and retry.")
        return 1

    try:
        engine = get_engine()
        with engine.connect() as conn:
            ping = conn.execute(text("SELECT 1")).scalar_one()
            db_name = conn.execute(text("SELECT current_database()")).scalar_one()
            pg_version = conn.execute(text("SELECT version()")).scalar_one()
            existing_tables = conn.execute(
                text(
                    "SELECT tablename FROM pg_tables "
                    "WHERE schemaname = 'public' ORDER BY tablename"
                )
            ).scalars().all()
    except SQLAlchemyError as exc:
        # Print only the exception type and message summary without leaking the URL.
        print(f"FAIL: Database connection failed ({type(exc).__name__}).")
        print(f"Detail: {exc.orig if getattr(exc, 'orig', None) else 'Check host, SSL, and credentials.'}")
        return 2
    except Exception as exc:
        print(f"FAIL: Unexpected error ({type(exc).__name__}).")
        return 2

    print("SUCCESS: Connected to PostgreSQL.")
    print(f"  SELECT 1 result : {ping}")
    print(f"  Database name   : {db_name}")
    print(f"  Server version  : {pg_version.split(',')[0]}")
    print(f"  Public tables   : {existing_tables if existing_tables else '(none yet — as expected)'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
