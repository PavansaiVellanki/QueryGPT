"""Request/response models for NL query and SQL generation."""
from pydantic import BaseModel
from typing import Optional


class ExtractedIntent(BaseModel):
    """Structured extraction from user's natural language question."""
    intent: str  # e.g. "list", "aggregate", "filter", "count"
    table_hints: list[str] = []  # suspected table names
    column_hints: list[str] = []  # suspected column names
    entity_hints: list[str] = []  # other entities (e.g. "order", "customer")
    time_range: Optional[str] = None  # e.g. "last 30 days"
    metrics: list[str] = []  # e.g. "count", "sum", "average"
    filters: list[str] = []  # filter descriptions


class QueryRequest(BaseModel):
    question: str


class QueryResponse(BaseModel):
    success: bool
    data: Optional[list[dict]] = None  # tabular rows
    columns: Optional[list[str]] = None
    sql: Optional[str] = None
    error: Optional[str] = None
    message: Optional[str] = None
