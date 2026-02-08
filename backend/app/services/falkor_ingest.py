"""
Ingest only database metadata into FalkorDB (no row/transactional data).
Graph: Table and Column nodes; HAS_COLUMN, JOINS_WITH, BELONGS_TO_DOMAIN edges.
"""
from app.models.schema_models import SchemaMetadata
from app.services.falkor_client import get_schema_graph
from app.configs.config import Config


def _cypher_str(s: str) -> str:
    """Escape single quotes for Cypher string (double the quote)."""
    if s is None:
        return "''"
    return "'" + str(s).replace("'", "''") + "'"


def ingest_schema_into_falkor(metadata: SchemaMetadata) -> dict:
    """
    Ingest schema metadata into FalkorDB. Replaces existing schema graph content
    for the configured graph (no merge of row data; schema only).
    """
    graph = get_schema_graph()
    config = Config()
    schema_name = config.MYSQL_DB_NAME or "default"

    # Clear existing schema graph (we replace fully each ingest)
    try:
        graph.query("MATCH (n) DETACH DELETE n")
    except Exception:
        pass

    # Create Table nodes and Column nodes with HAS_COLUMN
    for table in metadata.tables:
        t_schema = _cypher_str(table.schema_name)
        t_name = _cypher_str(table.name)
        graph.query(
            f"MERGE (t:Table {{schema: {t_schema}, name: {t_name}}})"
        )
        for col in table.columns:
            c_table_schema = _cypher_str(table.schema_name)
            c_table_name = _cypher_str(table.name)
            c_name = _cypher_str(col.name)
            c_type = _cypher_str(col.data_type)
            pk = "true" if col.is_primary_key else "false"
            fk = "true" if col.is_foreign_key else "false"
            graph.query(
                f"""
                MERGE (t:Table {{schema: {c_table_schema}, name: {c_table_name}}})
                MERGE (c:Column {{table_schema: {c_table_schema}, table_name: {c_table_name}, name: {c_name}, data_type: {c_type}, is_primary_key: {pk}, is_foreign_key: {fk}}})
                MERGE (t)-[:HAS_COLUMN]->(c)
                """
            )

    # Create JOINS_WITH edges (Table -> Table, with from_column, to_column on relationship)
    s_quoted = _cypher_str(schema_name)
    for rel in metadata.join_relationships:
        from_t = _cypher_str(rel.from_table)
        to_t = _cypher_str(rel.to_table)
        from_c = _cypher_str(rel.from_column)
        to_c = _cypher_str(rel.to_column)
        graph.query(
            f"""
            MATCH (t1:Table {{schema: {s_quoted}, name: {from_t}}})
            MATCH (t2:Table {{schema: {s_quoted}, name: {to_t}}})
            MERGE (t1)-[:JOINS_WITH {{from_column: {from_c}, to_column: {to_c}}}]->(t2)
            """
        )

    # Optional: BELONGS_TO_DOMAIN. Create a generic "default" domain and attach tables.
    domain_name = _cypher_str("default")
    graph.query(
        f"MERGE (d:Domain {{name: {domain_name}}})"
    )
    for table in metadata.tables:
        t_schema = _cypher_str(table.schema_name)
        t_name = _cypher_str(table.name)
        graph.query(
            f"""
            MATCH (t:Table {{schema: {t_schema}, name: {t_name}}})
            MATCH (d:Domain {{name: {domain_name}}})
            MERGE (t)-[:BELONGS_TO_DOMAIN]->(d)
            """
        )

    return {"status": "ok", "tables": len(metadata.tables), "joins": len(metadata.join_relationships)}
