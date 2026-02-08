"""Schema metadata models (no row data)."""
from pydantic import BaseModel
from typing import Optional


class ColumnMeta(BaseModel):
    name: str
    data_type: str
    is_primary_key: bool = False
    is_foreign_key: bool = False
    referenced_table: Optional[str] = None
    referenced_column: Optional[str] = None


class TableMeta(BaseModel):
    schema_name: str
    name: str
    columns: list[ColumnMeta]


class JoinRelationship(BaseModel):
    from_table: str
    from_column: str
    to_table: str
    to_column: str


class SchemaMetadata(BaseModel):
    """Database schema metadata only (tables, columns, keys, joins). No row data."""
    tables: list[TableMeta]
    join_relationships: list[JoinRelationship]
