"""
Orchestrate: NL question -> router (light LLM) -> data_query path or generic reply.
FalkorDB stores schema truth, LLM generates SQL, database is the only source of real data.
"""
from app.services.llm_service import (
    classify_intent,
    reply_to_generic,
    extract_intent_and_entities,
    generate_sql,
)
from app.services.falkor_query import get_relevant_schema
from app.services.sql_validator import validate_sql
from app.services.db_executor import execute_read_only_sql
from app.services.query_logger import log_query
from app.configs.config import Config


def run_nl_query(question: str) -> dict:
    """
    Run the full pipeline:
    0. Classify with light model: data_query vs generic
    1. If generic -> reply with main model (conversation ok; jokes restricted), return
    2. If data_query -> extract intent/entities (main model), FalkorDB schema + joins, generate SQL, validate, execute
    """
    sql = None
    try:
        # 0. Router: light model classifies intent
        intent = classify_intent(question)
        if intent == "generic":
            message = reply_to_generic(question)
            return {
                "success": True,
                "data": None,
                "columns": None,
                "sql": None,
                "error": None,
                "message": message,
            }

        # 1. Extract (data_query path)
        extracted = extract_intent_and_entities(question)
        table_hints = extracted.table_hints or []
        column_hints = extracted.column_hints or []
        entity_hints = extracted.entity_hints or []

        # 2. FalkorDB: tables, columns, join paths (no hallucinated joins)
        schema = get_relevant_schema(
            table_hints=table_hints,
            column_hints=column_hints,
            entity_hints=entity_hints,
        )
        tables = schema.get("tables", [])
        columns = schema.get("columns", [])
        join_conditions = schema.get("join_conditions", [])

        if not tables and not columns:
            log_query(question, "", False, "No schema found in FalkorDB for this question", row_count=0)
            return {
                "success": False,
                "data": None,
                "columns": None,
                "sql": None,
                "error": "No relevant schema found. Run schema ingest first or rephrase the question.",
                "message": None,
            }

        # 3. Generate SQL
        config = Config()
        sql = generate_sql(
            question=question,
            tables=tables,
            columns=columns,
            join_conditions=join_conditions,
            dialect=config.SQL_DIALECT,
        )

        # 4. Validate
        allowed_tables = [t.get("name", "") for t in tables]
        valid, err = validate_sql(sql, allowed_tables, columns)
        if not valid:
            log_query(question, sql, False, err, row_count=0)
            return {
                "success": False,
                "data": None,
                "columns": None,
                "sql": sql,
                "error": err,
                "message": None,
            }

        # 5. Execute
        success, cols, rows, exec_err = execute_read_only_sql(sql)
        if not success:
            log_query(question, sql, False, exec_err, row_count=0)
            return {
                "success": False,
                "data": None,
                "columns": None,
                "sql": sql,
                "error": exec_err,
                "message": None,
            }

        # 6. Log success
        log_query(question, sql, True, row_count=len(rows))

        return {
            "success": True,
            "data": rows,
            "columns": cols,
            "sql": sql,
            "error": None,
            "message": f"Returned {len(rows)} row(s).",
        }
    except Exception as e:
        log_query(question, sql or "", False, str(e), row_count=0)
        return {
            "success": False,
            "data": None,
            "columns": None,
            "sql": sql,
            "error": str(e),
            "message": None,
        }
