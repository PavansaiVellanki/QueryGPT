"""
Execute validated read-only SQL against the source database.
Fetch real query results on demand; do not store results in FalkorDB.
"""
from app.configs.config import Config
from app.configs.db_config import DBConfig


def execute_read_only_sql(sql: str) -> tuple[bool, list[str], list[dict], str]:
    """
    Execute SQL against the source DB. Returns (success, columns, rows, error_message).
    Rows are list of dicts (column -> value). Optional: truncate to MAX_QUERY_ROWS if set.
    """
    try:
        db = DBConfig().get_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute(sql)
        rows = cursor.fetchall()
        if rows:
            columns = list(rows[0].keys())
        else:
            columns = [d[0] for d in (cursor.description or [])]
        cursor.close()
        max_rows = getattr(Config(), "MAX_QUERY_ROWS", 0) or 0
        if max_rows > 0 and len(rows) > max_rows:
            rows = rows[:max_rows]
        return True, columns, rows, ""
    except Exception as e:
        return False, [], [], str(e)
