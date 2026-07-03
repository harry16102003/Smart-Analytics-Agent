from typing import Any

from pydantic import BaseModel, Field


class QuestionRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)


class GenerateResponse(BaseModel):
    sql_query: str
    approval_token: str
    approval_expires_in: int
    provider: str


class ExecuteRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    sql_query: str = Field(min_length=6, max_length=5000)
    approval_token: str = Field(min_length=20, max_length=5000)


class QueryResult(BaseModel):
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int
    duration_ms: int
    limited: bool


class ExecuteResponse(BaseModel):
    final_answer: str
    provider: str
    result: QueryResult

