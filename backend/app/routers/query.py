"""Natural language query: question -> FalkorDB schema + LLM SQL -> validation -> execution."""
from fastapi import APIRouter
from pydantic import BaseModel
from app.models.query_models import QueryRequest, QueryResponse
from app.services.query_orchestrator import run_nl_query

router = APIRouter(prefix="/query", tags=["query"])


@router.post("", response_model=QueryResponse)
def natural_language_query(req: QueryRequest):
    """
    Submit a natural language question. The system will:
    - Extract intent and entities (LLM)
    - Retrieve relevant tables, columns, and join paths from FalkorDB
    - Generate read-only SQL (LLM) using only provided schema and joins
    - Validate and execute against the source database
    - Return tabular results (no storage in FalkorDB)
    """
    result = run_nl_query(req.question)
    return QueryResponse(
        success=result["success"],
        data=result.get("data"),
        columns=result.get("columns"),
        sql=result.get("sql"),
        error=result.get("error"),
        message=result.get("message"),
    )


class FeedbackRequest(BaseModel):
    question: str
    sql: str
    success: bool
    feedback: str = ""


@router.post("/feedback")
def submit_feedback(req: FeedbackRequest):
    """Optional: submit feedback for a prior query for system improvement."""
    from app.services.query_logger import log_query
    log_query(req.question, req.sql, req.success, feedback=req.feedback or None)
    return {"status": "ok", "message": "Feedback logged."}
