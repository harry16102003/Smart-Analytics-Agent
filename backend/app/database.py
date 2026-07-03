import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import pymysql
from pymysql.connections import Connection
from pymysql.cursors import DictCursor

from .config import settings


@contextmanager
def database_connection() -> Iterator[Connection]:
    connection_options = {
        "host": settings.db_host,
        "port": settings.db_port,
        "user": settings.db_user,
        "password": settings.db_password,
        "database": settings.db_name,
        "cursorclass": DictCursor,
        "connect_timeout": 8,
        "read_timeout": max(2, settings.query_timeout_ms // 1000 + 2),
        "write_timeout": 8,
        "autocommit": False,
    }
    if settings.db_ssl_ca:
        connection_options.update(
            ssl_ca=settings.db_ssl_ca,
            ssl_verify_cert=True,
            ssl_verify_identity=True,
        )

    connection = pymysql.connect(**connection_options)
    try:
        yield connection
    finally:
        connection.close()


def _json_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def execute_read_only(query: str) -> tuple[list[dict[str, Any]], list[str], int]:
    started = time.perf_counter()
    with database_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION READ ONLY")
            cursor.execute(f"SET SESSION MAX_EXECUTION_TIME = {settings.query_timeout_ms}")
            cursor.execute(query)
            raw_rows = cursor.fetchall()
            columns = [description[0] for description in (cursor.description or [])]
            connection.rollback()

    rows = [
        {key: _json_value(value) for key, value in row.items()}
        for row in raw_rows
    ]
    duration_ms = round((time.perf_counter() - started) * 1000)
    return rows, columns, duration_ms


def database_is_ready() -> bool:
    with database_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 AS ok")
            return cursor.fetchone() == {"ok": 1}
