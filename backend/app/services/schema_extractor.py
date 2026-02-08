"""
Extract database schema metadata only (no row/transactional data).
Supports MySQL; structure allows adding PostgreSQL, Snowflake, BigQuery later.
"""
from typing import Any
from app.models.schema_models import (
    SchemaMetadata,
    TableMeta,
    ColumnMeta,
    JoinRelationship,
)


def extract_mysql_schema(cursor: Any, schema_name: str) -> SchemaMetadata:
    """
    Extract tables, columns, primary keys, and foreign keys from MySQL
    using INFORMATION_SCHEMA. No row data is read.
    """
    tables: list[TableMeta] = []
    join_relationships: list[JoinRelationship] = []

    # Tables in schema
    cursor.execute(
        """
        SELECT TABLE_NAME
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_SCHEMA = %s AND TABLE_TYPE = 'BASE TABLE'
        ORDER BY TABLE_NAME
        """,
        (schema_name,),
    )
    table_names = [row[0] for row in cursor.fetchall()]

    # Columns with key info
    cursor.execute(
        """
        SELECT
            c.TABLE_NAME,
            c.COLUMN_NAME,
            c.DATA_TYPE,
            c.COLUMN_TYPE,
            c.IS_NULLABLE,
            c.COLUMN_KEY,
            k.REFERENCED_TABLE_SCHEMA,
            k.REFERENCED_TABLE_NAME,
            k.REFERENCED_COLUMN_NAME
        FROM INFORMATION_SCHEMA.COLUMNS c
        LEFT JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE k
            ON c.TABLE_SCHEMA = k.TABLE_SCHEMA
            AND c.TABLE_NAME = k.TABLE_NAME
            AND c.COLUMN_NAME = k.COLUMN_NAME
            AND k.REFERENCED_TABLE_NAME IS NOT NULL
        WHERE c.TABLE_SCHEMA = %s
        ORDER BY c.TABLE_NAME, c.ORDINAL_POSITION
        """,
        (schema_name,),
    )
    rows = cursor.fetchall()

    # Group by table
    table_columns: dict[str, list[ColumnMeta]] = {t: [] for t in table_names}
    for row in rows:
        table_name, col_name, data_type, column_type, is_nullable, column_key, ref_schema, ref_table, ref_col = row
        if table_name not in table_columns:
            table_columns[table_name] = []
        is_pk = (column_key or "").upper() == "PRI"
        is_fk = ref_table is not None and ref_col is not None
        table_columns[table_name].append(
            ColumnMeta(
                name=col_name,
                data_type=data_type or (column_type or "unknown"),
                is_primary_key=is_pk,
                is_foreign_key=is_fk,
                referenced_table=ref_table,
                referenced_column=ref_col,
            )
        )

    for table_name in table_names:
        cols = table_columns.get(table_name, [])
        tables.append(
            TableMeta(schema_name=schema_name, name=table_name, columns=cols)
        )
        for col in cols:
            if col.is_foreign_key and col.referenced_table and col.referenced_column:
                join_relationships.append(
                    JoinRelationship(
                        from_table=table_name,
                        from_column=col.name,
                        to_table=col.referenced_table,
                        to_column=col.referenced_column,
                    )
                )

    return SchemaMetadata(tables=tables, join_relationships=join_relationships)
