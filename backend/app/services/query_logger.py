"""
Log user queries, generated SQL, execution success/failure, and feedback for system improvement.
"""
import json
import os
from datetime import datetime
from pathlib import Path


def _log_dir() -> Path:
    d = Path(__file__).resolve().parent.parent.parent / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def log_query(
    user_question: str,
    generated_sql: str,
    success: bool,
    error_message: str | None = None,
    feedback: str | None = None,
    row_count: int | None = None,
):
    """Append a structured log entry (JSONL) for each query."""
    entry = {
        "ts": datetime.utcnow().isoformat() + "Z",
        "question": user_question,
        "sql": generated_sql,
        "success": success,
        "error": error_message,
        "feedback": feedback,
        "row_count": row_count,
    }
    path = _log_dir() / "query_log.jsonl"
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
