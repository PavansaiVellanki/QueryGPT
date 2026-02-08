"""Schema ingestion: extract metadata from source DB and ingest into FalkorDB (no row data)."""
from fastapi import APIRouter, HTTPException
from app.configs.db_config import DBConfig
from app.services.schema_extractor import extract_mysql_schema
from app.services.falkor_ingest import ingest_schema_into_falkor
from app.configs.config import Config

router = APIRouter(prefix="/ingest", tags=["ingest"])


@router.post("/schema")
def ingest_schema():
    """
    Ingest only database metadata into FalkorDB: table names, column names,
    primary keys, foreign keys, and join relationships. No row-level data.
    """
    try:
        config = Config()
        schema_name = config.MYSQL_DB_NAME or "orders"
        db = DBConfig().get_db()
        cursor = db.cursor()
        metadata = extract_mysql_schema(cursor, schema_name)
        cursor.close()
        result = ingest_schema_into_falkor(metadata)
        return {"status": "ok", "message": "Schema ingested into FalkorDB.", "detail": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
