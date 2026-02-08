"""
FalkorDB client: connect and get graph. Used for schema graph only (no row data).
"""
from falkordb import FalkorDB
from app.configs.config import Config


def get_falkor_client() -> FalkorDB:
    config = Config()
    return FalkorDB(host=config.FALKOR_DB_HOST, port=config.FALKOR_DB_PORT)


def get_schema_graph():
    """Return the schema graph instance."""
    client = get_falkor_client()
    config = Config()
    return client.select_graph(config.FALKOR_GRAPH_NAME)
