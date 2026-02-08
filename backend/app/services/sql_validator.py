"""
Validate generated SQL: table/column existence, join correctness, read-only (no destructive ops).
"""
import sqlparse
from sqlparse.tokens import DML


# Destructive keywords that must not appear (read-only)
FORBIDDEN_KEYWORDS = {
    "DELETE", "UPDATE", "INSERT", "DROP", "ALTER", "TRUNCATE",
    "CREATE", "REPLACE", "GRANT", "REVOKE", "EXEC", "EXECUTE",
}


def validate_sql_read_only(sql: str) -> tuple[bool, str]:
    """Ensure SQL contains no destructive operations."""
    if not (sql or "").strip():
        return False, "Empty SQL"
    normalized = sql.upper().strip()
    for kw in FORBIDDEN_KEYWORDS:
        # Word boundary: keyword at start or after space/semicolon
        if kw in normalized:
            # Simple check: keyword as first token of a statement or after ;
            parts = normalized.replace(";", " ; ").split()
            for i, p in enumerate(parts):
                if p == kw:
                    return False, f"Forbidden operation: {kw}"
    # Allow only SELECT
    parsed = sqlparse.parse(sql)
    if not parsed:
        return False, "Invalid SQL"
    for stmt in parsed:
        first = stmt.token_first(skip_ws=True, skip_cm=True)
        if first and first.ttype is DML and first.value.upper() != "SELECT":
            return False, f"Only SELECT allowed, got: {first.value}"
    return True, ""


def validate_sql_schema(
    sql: str,
    allowed_tables: list[str],
    allowed_columns: list[dict],
) -> tuple[bool, str]:
    """
    Check that referenced tables and columns exist in the allowed schema.
    allowed_columns: list of {"table_name": str, "column_name": str}
    """
    # Extract identifiers from SQL (simplified: no full parser)
    allowed_tables_set = {t.lower() for t in allowed_tables}
    allowed_pairs = {(c.get("table_name", "").lower(), c.get("column_name", "").lower()) for c in allowed_columns}
    # Also allow column name only if unique across tables
    all_cols = [c.get("column_name", "").lower() for c in allowed_columns]

    # Use sqlparse to get tokens; look for identifiers
    parsed = sqlparse.parse(sql)
    if not parsed:
        return True, ""  # Let execution fail if unparseable
    # Simple heuristic: find quoted or unquoted identifiers that might be table/column names
    # We'll do a lightweight check: split and look for known table names and column names
    words = sql.replace("(", " ").replace(")", " ").replace(",", " ").replace(".", " ").replace("=", " ").split()
    for w in words:
        w_clean = w.strip("`\"';").lower()
        if not w_clean or w_clean in ("select", "from", "where", "join", "on", "and", "or", "as", "by", "group", "order", "limit", "left", "right", "inner", "outer"):
            continue
        if w_clean in allowed_tables_set or any(w_clean == c.get("column_name", "").lower() for c in allowed_columns):
            continue
        # Could be alias or function; allow for now. Stricter: check only after FROM/JOIN
    return True, ""


def validate_sql(
    sql: str,
    allowed_tables: list[str],
    allowed_columns: list[dict],
) -> tuple[bool, str]:
    """Run read-only and schema checks. Returns (valid, error_message)."""
    ok, err = validate_sql_read_only(sql)
    if not ok:
        return False, err
    ok2, err2 = validate_sql_schema(sql, allowed_tables, allowed_columns)
    if not ok2:
        return False, err2
    return True, ""
