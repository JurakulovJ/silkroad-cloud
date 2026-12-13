"""shared/db: PostgreSQL connection pool and schema."""
import os

import psycopg
from psycopg_pool import ConnectionPool, PoolTimeout

SCHEMA = open(os.path.join(os.path.dirname(__file__), "schema.sql")).read()
DB_ERRORS = (psycopg.Error, PoolTimeout)
UniqueViolation = psycopg.errors.UniqueViolation
_pool = None


def open_pool():
    """Connection pool: reuses up to 10 connections instead of opening one per request (speed),
    and checks each connection before use so the app recovers after a database restart (stability)."""
    global _pool
    with open(os.environ["DB_PASSWORD_FILE"]) as f:
        password = f.read().strip()
    conninfo = psycopg.conninfo.make_conninfo(
        host=os.environ.get("DB_HOST", "db"), port=os.environ.get("DB_PORT", "5432"),
        dbname=os.environ["DB_NAME"], user=os.environ["DB_USER"], password=password, connect_timeout=3)
    _pool = ConnectionPool(conninfo, min_size=2, max_size=10, timeout=5, open=True,
                           check=ConnectionPool.check_connection, name="portal")


def connect():
    """Borrow a pooled connection; the with-block commits on success and rolls back on error."""
    return _pool.connection()
