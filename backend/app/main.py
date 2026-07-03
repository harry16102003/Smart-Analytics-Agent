import logging
import time
import uuid

import pymysql
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from .analytics import generate_sql_for_question, summarize_results
from .config import settings
from .database import database_is_ready, execute_read_only
from .schemas import (
    ExecuteRequest,
    ExecuteResponse,
    GenerateResponse,
    QueryResult,
    QuestionRequest,
)
from .security import (
    QueryPolicyError,
    issue_approval_token,
    validate_and_bound_query,
    verify_approval_token,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("smart-analytics")

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Human-approved natural-language analytics API.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-Request-ID"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))[:128]
    started = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "request_id=%s method=%s path=%s status=%s duration_ms=%s",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        round((time.perf_counter() - started) * 1000),
    )
    return response


@app.get("/live", tags=["health"])
def liveness():
    return {"status": "alive", "version": app.version}


@app.get("/health", tags=["health"])
def readiness():
    try:
        if database_is_ready():
            return {"status": "ready", "database": "connected", "version": app.version}
    except Exception as error:
        logger.warning("Database readiness check failed: %s", error)
    raise HTTPException(status_code=503, detail="Database is unavailable.")


@app.post("/generate-sql", response_model=GenerateResponse, tags=["analytics"])
def generate_sql(request: QuestionRequest):
    question = request.question.strip()
    try:
        generated_sql, provider = generate_sql_for_question(question)
        sql_query = validate_and_bound_query(generated_sql)
        return GenerateResponse(
            sql_query=sql_query,
            approval_token=issue_approval_token(question, sql_query),
            approval_expires_in=settings.approval_ttl_seconds,
            provider=provider,
        )
    except (ValueError, QueryPolicyError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        logger.exception("SQL generation failed")
        raise HTTPException(
            status_code=502, detail="The analytics model is currently unavailable."
        ) from error


@app.post("/execute-sql", response_model=ExecuteResponse, tags=["analytics"])
def execute_sql(request: ExecuteRequest):
    question = request.question.strip()
    sql_query = request.sql_query.strip()
    try:
        verify_approval_token(request.approval_token, question, sql_query)
        bounded_query = validate_and_bound_query(sql_query)
        if bounded_query != sql_query:
            raise QueryPolicyError("The approved SQL is not in canonical form. Generate it again.")
        rows, columns, duration_ms = execute_read_only(bounded_query)
        answer, provider = summarize_results(question, rows)
        return ExecuteResponse(
            final_answer=answer,
            provider=provider,
            result=QueryResult(
                columns=columns,
                rows=rows,
                row_count=len(rows),
                duration_ms=duration_ms,
                limited=len(rows) >= settings.max_result_rows,
            ),
        )
    except QueryPolicyError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except pymysql.MySQLError as error:
        logger.exception("Database query failed")
        raise HTTPException(
            status_code=500, detail="The database could not execute that query."
        ) from error
    except Exception as error:
        logger.exception("Query execution failed")
        raise HTTPException(status_code=500, detail="The query could not be completed.") from error
