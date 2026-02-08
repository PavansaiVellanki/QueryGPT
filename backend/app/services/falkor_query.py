"""
Query FalkorDB schema graph for relevant tables, columns, and valid join paths.
All joins are resolved via graph traversal; no LLM-inferred joins.
"""
from app.services.falkor_client import get_schema_graph
from app.configs.config import Config


def _cypher_str(s: str) -> str:
    return "'" + str(s).replace("'", "''") + "'"


def get_relevant_schema(
    table_hints: list[str] | None = None,
    column_hints: list[str] | None = None,
    entity_hints: list[str] | None = None,
) -> dict:
    """
    Query FalkorDB for:
    - Relevant tables (by name or entity hint)
    - Their columns
    - Valid join paths between those tables (graph traversal only)

    Returns dict with: tables, columns, join_conditions (explicit list for SQL generation).
    """
    graph = get_schema_graph()
    config = Config()
    schema_name = config.MYSQL_DB_NAME or "default"
    s_quoted = _cypher_str(schema_name)

    table_hints = table_hints or []
    column_hints = column_hints or []
    entity_hints = entity_hints or []
    all_hints = [h.strip().lower() for h in table_hints + column_hints + entity_hints if h and h.strip()]

    # If no hints, return full schema (all tables, columns, joins)
    if not all_hints:
        result = graph.query(
            f"""
            MATCH (t:Table {{schema: {s_quoted}}})-[:HAS_COLUMN]->(c:Column)
            RETURN t.name AS table_name, t.schema AS schema_name,
                   c.name AS column_name, c.data_type AS data_type,
                   c.is_primary_key AS is_primary_key, c.is_foreign_key AS is_foreign_key
            ORDER BY t.name, c.name
            """
        )
        tables_set = set()
        columns_list = []
        if result.result_set:
            for row in result.result_set:
                tname = row[0]
                sch = row[1]
                cname = row[2]
                dtype = row[3]
                pk = row[4]
                fk = row[5]
                tables_set.add((sch, tname))
                columns_list.append({
                    "table_schema": sch,
                    "table_name": tname,
                    "column_name": cname,
                    "data_type": dtype,
                    "is_primary_key": pk,
                    "is_foreign_key": fk,
                })
        tables_list = [{"schema_name": s, "name": n} for s, n in sorted(tables_set)]
        join_conditions = _get_all_join_conditions(graph, s_quoted, [t["name"] for t in tables_list])
        return {
            "tables": tables_list,
            "columns": columns_list,
            "join_conditions": join_conditions,
        }

    # Match tables: name in hints or contains any hint
    tables_found = set()
    columns_list = []
    # Get all tables and columns in schema; filter in code for flexible matching
    result = graph.query(
        f"""
        MATCH (t:Table {{schema: {s_quoted}}})-[:HAS_COLUMN]->(c:Column)
        RETURN t.name AS table_name, t.schema AS schema_name,
               c.name AS column_name, c.data_type AS data_type,
               c.is_primary_key AS is_primary_key, c.is_foreign_key AS is_foreign_key
        ORDER BY t.name, c.name
        """
    )
    if result.result_set:
        for row in result.result_set:
            tname, sch, cname, dtype, pk, fk = row[0], row[1], row[2], row[3], row[4], row[5]
            tname_lower = (tname or "").lower()
            cname_lower = (cname or "").lower()
            # Include table if its name or any column matches hints
            if any(h in tname_lower or h in cname_lower for h in all_hints):
                tables_found.add((sch, tname))
                columns_list.append({
                    "table_schema": sch,
                    "table_name": tname,
                    "column_name": cname,
                    "data_type": dtype,
                    "is_primary_key": pk,
                    "is_foreign_key": fk,
                })
        # If we matched columns but want to include full table columns for those tables, fetch all columns for matched tables
        if tables_found and columns_list:
            tables_to_fetch = {t[1] for t in tables_found}
            result2 = graph.query(
                f"""
                MATCH (t:Table {{schema: {s_quoted}}})-[:HAS_COLUMN]->(c:Column)
                WHERE t.name IN [{",".join(_cypher_str(t) for t in tables_to_fetch)}]
                RETURN t.name, t.schema, c.name, c.data_type, c.is_primary_key, c.is_foreign_key
                ORDER BY t.name, c.name
                """
            )
            columns_list = []
            tables_set = set()
            if result2.result_set:
                for row in result2.result_set:
                    tname, sch, cname, dtype, pk, fk = row[0], row[1], row[2], row[3], row[4], row[5]
                    tables_set.add((sch, tname))
                    columns_list.append({
                        "table_schema": sch,
                        "table_name": tname,
                        "column_name": cname,
                        "data_type": dtype,
                        "is_primary_key": pk,
                        "is_foreign_key": fk,
                    })
            tables_list = [{"schema_name": s, "name": n} for s, n in sorted(tables_set)]
        else:
            tables_list = [{"schema_name": s, "name": n} for s, n in sorted(tables_found)]
    else:
        tables_list = []
        columns_list = []

    table_names = [t["name"] for t in tables_list]
    join_conditions = _get_all_join_conditions(graph, s_quoted, table_names)

    return {
        "tables": tables_list,
        "columns": columns_list,
        "join_conditions": join_conditions,
    }


def _get_all_join_conditions(graph, schema_quoted: str, table_names: list[str]) -> list[dict]:
    """Get explicit join conditions from FalkorDB JOINS_WITH edges between given tables."""
    if not table_names:
        return []
    # Get all JOINS_WITH between our tables
    t_list = ",".join(_cypher_str(t) for t in table_names)
    q = f"""
    MATCH (t1:Table {{schema: {schema_quoted}}})-[r:JOINS_WITH]->(t2:Table {{schema: {schema_quoted}}})
    WHERE t1.name IN [{t_list}] AND t2.name IN [{t_list}]
    RETURN t1.name, t2.name, r.from_column, r.to_column
    """
    result = graph.query(q)
    join_conditions = []
    if result.result_set:
        for row in result.result_set:
            t1, t2, from_col, to_col = row[0], row[1], row[2], row[3]
            join_conditions.append({
                "from_table": t1,
                "from_column": from_col,
                "to_table": t2,
                "to_column": to_col,
            })
    return join_conditions
