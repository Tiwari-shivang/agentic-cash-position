import time
from contextlib import contextmanager
from typing import Optional

import pytds

from app.config import settings
from app.logging.audit_logger import get_logger


logger = get_logger(__name__)


def _parse_connection_string(conn_str: str) -> dict:
    result = {}
    for part in conn_str.split(";"):
        if not part.strip():
            continue
        if "=" not in part:
            continue
        key, val = part.split("=", 1)
        result[key.strip().lower()] = val.strip()
    return result


def _create_connection():
    conn_str = settings.db_connection_string or settings.db_dsn
    if not conn_str:
        raise RuntimeError("DB connection info is not configured. Set DB_CONNECTION_STRING or DB_DSN.")

    params = _parse_connection_string(conn_str)
    server = params.get("server") or params.get("data source")
    database = params.get("database") or params.get("initial catalog")
    user = params.get("uid") or params.get("user") or params.get("username")
    password = params.get("pwd") or params.get("password")

    if not server or not database:
        raise RuntimeError("DB connection string missing SERVER or DATABASE.")

    port = 1433
    if "," in server:
        host, port_str = server.split(",", 1)
        server = host
        try:
            port = int(port_str)
        except ValueError:
            port = 1433
    elif params.get("port"):
        try:
            port = int(params.get("port"))
        except ValueError:
            port = 1433

    command_timeout = int(params.get("command timeout", "0") or 0)
    login_timeout = int(params.get("connection timeout", params.get("login timeout", "5")) or 5)
    return pytds.connect(
        server=server,
        database=database,
        user=user,
        password=password,
        port=port,
        timeout=command_timeout or None,
        login_timeout=login_timeout,
        autocommit=False,
    )


@contextmanager
def db_connection():
    conn = None
    try:
        conn = _create_connection()
        yield conn
        conn.commit()
    except Exception as exc:  # pragma: no cover - defensive logging
        logger.exception("DB connection attempt failed")
        if conn:
            try:
                conn.rollback()
            except Exception:
                pass
        raise
    finally:
        if conn:
            conn.close()
