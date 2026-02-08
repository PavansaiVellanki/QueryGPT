from dotenv import load_dotenv
import os

load_dotenv()

class Config:
    # GenAI Config
    GENAI_API_KEY = os.getenv("GENAI_API_KEY")
    GENAI_MODEL = os.getenv("GENAI_MODEL")  # heavy: extraction, SQL, generic replies
    GENAI_ROUTER_MODEL = os.getenv("GENAI_ROUTER_MODEL", "gemini-2.5-flash-lite")  # light: classify only
    EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL")
    # MySQL DB Config
    MYSQL_DB_URL = os.getenv("MYSQL_DB_URL")
    MYSQL_DB_PORT = os.getenv("MYSQL_DB_PORT")
    MYSQL_DB_USER = os.getenv("MYSQL_DB_USER")
    MYSQL_DB_PASSWORD = os.getenv("MYSQL_DB_PASSWORD")
    MYSQL_DB_NAME = os.getenv("MYSQL_DB_NAME")
    # Falkor DB Config (schema graph only; no row data)
    _falkor_url = os.getenv("FALKOR_DB_URL") or ""
    FALKOR_DB_HOST = os.getenv("FALKOR_DB_HOST") or (
        _falkor_url.replace("http://", "").replace("https://", "").split(":")[0] or "localhost"
    )
    FALKOR_DB_PORT = int(os.getenv("FALKOR_DB_PORT", "6379"))
    FALKOR_GRAPH_NAME = os.getenv("FALKOR_GRAPH_NAME", "schema")
    # SQL dialect for code generation (mysql, postgresql, snowflake, bigquery)
    SQL_DIALECT = os.getenv("SQL_DIALECT", "mysql")
    # Optional: max rows to return (truncate results if exceeded); 0 = no limit
    MAX_QUERY_ROWS = int(os.getenv("MAX_QUERY_ROWS", "0"))