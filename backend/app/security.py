import base64
import hashlib
import hmac
import json
import time

from sqlglot import exp, parse
from sqlglot.errors import ParseError

from .config import settings

ALLOWED_TABLES = {"ecommerce_transactions"}
ALLOWED_COLUMNS = {
    "transaction_id",
    "user_id",
    "amount",
    "status",
    "transaction_date",
}
ALLOWED_FUNCTIONS = {
    "AVG",
    "COALESCE",
    "COUNT",
    "DATE",
    "DATE_FORMAT",
    "DAY",
    "IFNULL",
    "LOWER",
    "MAX",
    "MIN",
    "MONTH",
    "ROUND",
    "SUM",
    "UPPER",
    "YEAR",
}


class QueryPolicyError(ValueError):
    """Raised when generated SQL falls outside the analytics read policy."""


def validate_and_bound_query(query: str) -> str:
    try:
        statements = parse(query, read="mysql")
    except ParseError as error:
        raise QueryPolicyError("The generated SQL could not be parsed safely.") from error

    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise QueryPolicyError("Only one read-only SELECT query can be executed.")

    statement = statements[0]
    aliases = {alias.alias.lower() for alias in statement.find_all(exp.Alias) if alias.alias}
    tables = list(statement.find_all(exp.Table))
    if not tables:
        raise QueryPolicyError("The query must read from the analytics dataset.")
    for table in tables:
        if table.name.lower() not in ALLOWED_TABLES or table.db or table.catalog:
            raise QueryPolicyError(f"Table '{table.name}' is not available for analytics.")

    for column in statement.find_all(exp.Column):
        if (
            column.name != "*"
            and column.name.lower() not in ALLOWED_COLUMNS
            and column.name.lower() not in aliases
        ):
            raise QueryPolicyError(f"Column '{column.name}' is not available for analytics.")

    for function in statement.find_all(exp.Func):
        function_names = {function.sql_name().upper()}
        if isinstance(function, exp.Anonymous):
            function_names.add(function.name.upper())
        if not function_names & ALLOWED_FUNCTIONS:
            raise QueryPolicyError(
                "The query contains a function that is not approved for analytics."
            )

    variable_types = tuple(
        node_type
        for node_type in (getattr(exp, "Parameter", None), getattr(exp, "SessionParameter", None))
        if node_type is not None
    )
    if variable_types and any(isinstance(node, variable_types) for node in statement.walk()):
        raise QueryPolicyError("Database variables are not available for analytics.")

    if statement.find(exp.Into) or statement.find(exp.Lock):
        raise QueryPolicyError("File output and locking clauses are prohibited.")

    limit = statement.args.get("limit")
    if limit is None:
        statement = statement.limit(settings.max_result_rows)
    else:
        expression = limit.expression
        if not isinstance(expression, exp.Literal) or not expression.is_int:
            raise QueryPolicyError("The result limit must be a fixed integer.")
        if int(expression.this) > settings.max_result_rows:
            statement = statement.limit(settings.max_result_rows)

    return statement.sql(dialect="mysql") + ";"


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def issue_approval_token(question: str, sql_query: str) -> str:
    payload = {
        "question_hash": hashlib.sha256(question.strip().encode()).hexdigest(),
        "sql_hash": hashlib.sha256(sql_query.strip().encode()).hexdigest(),
        "expires_at": int(time.time()) + settings.approval_ttl_seconds,
    }
    encoded = _b64encode(json.dumps(payload, separators=(",", ":")).encode())
    signature = hmac.new(
        settings.approval_secret.encode(), encoded.encode(), hashlib.sha256
    ).digest()
    return f"{encoded}.{_b64encode(signature)}"


def verify_approval_token(token: str, question: str, sql_query: str) -> None:
    try:
        encoded, supplied_signature = token.split(".", maxsplit=1)
        expected_signature = hmac.new(
            settings.approval_secret.encode(), encoded.encode(), hashlib.sha256
        ).digest()
        if not hmac.compare_digest(_b64decode(supplied_signature), expected_signature):
            raise QueryPolicyError("Query approval is invalid. Generate the query again.")
        payload = json.loads(_b64decode(encoded))
    except (ValueError, TypeError, json.JSONDecodeError) as error:
        raise QueryPolicyError("Query approval is invalid. Generate the query again.") from error

    if payload.get("expires_at", 0) < int(time.time()):
        raise QueryPolicyError("Query approval has expired. Generate the query again.")
    question_hash = hashlib.sha256(question.strip().encode()).hexdigest()
    sql_hash = hashlib.sha256(sql_query.strip().encode()).hexdigest()
    if not hmac.compare_digest(payload.get("question_hash", ""), question_hash):
        raise QueryPolicyError("The approved question was changed. Generate the query again.")
    if not hmac.compare_digest(payload.get("sql_hash", ""), sql_hash):
        raise QueryPolicyError("The approved SQL was changed. Generate the query again.")
