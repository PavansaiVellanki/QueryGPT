"""
LLM: (0) Router (light model): classify data_query vs generic.
     (1) Extract intent, entities, time ranges, metrics, filters from user question.
     (2) Generate read-only SQL from schema + explicit join paths + dialect.
     (3) Generic replies (conversation; jokes restricted via prompt).
FalkorDB stores schema truth; LLM generates SQL; database is the only source of real data.
"""
import json
import re
from typing import Literal
from google import genai
from app.configs.config import Config
from app.models.query_models import ExtractedIntent


def get_genai_client():
    config = Config()
    return genai.Client(api_key=config.GENAI_API_KEY)


def classify_intent(question: str) -> Literal["data_query", "generic"]:
    """
    Use the light (router) model to classify: data_query (need SQL + execution) vs generic (conversation, joke, etc.).
    Returns "data_query" or "generic".
    """
    client = get_genai_client()
    config = Config()
    prompt = f"""You are a classifier. Classify the user message into exactly one of: data_query, generic.

- data_query: the user is asking for information that should be answered by querying a database (e.g. "how many orders?", "list customers", "total revenue", "orders in January").
- generic: greeting, small talk, thanks, joke request, off-topic, or anything that is NOT a request for database-backed data.

User message: "{question}"

Respond with exactly one line: either "data_query" or "generic". No other text."""

    response = client.models.generate_content(
        model=config.GENAI_ROUTER_MODEL,
        contents=prompt,
    )
    text = (response.text or "").strip().lower()
    if "data_query" in text:
        return "data_query"
    return "generic"


def reply_to_generic(question: str) -> str:
    """
    Use the main model to reply to generic messages (conversation allowed; jokes restricted by prompt).
    """
    client = get_genai_client()
    config = Config()
    prompt = f"""You are a helpful assistant for a data-query product. The user may say hello, ask for a joke, or chat.

Rules:
- Be brief and friendly.
- If the user greets or makes small talk, respond naturally and offer to help with data questions.
- Do not tell jokes. If the user asks for a joke, politely say you are focused on helping with data questions only.
- For any other off-topic request, politely steer back to data questions.

User message: "{question}"

Reply in one or two short sentences. No code, no markdown."""

    response = client.models.generate_content(
        model=config.GENAI_MODEL,
        contents=prompt,
    )
    return (response.text or "").strip()


def extract_intent_and_entities(question: str) -> ExtractedIntent:
    """Use LLM to extract intent, entities, time ranges, metrics, filters from natural language."""
    client = get_genai_client()
    config = Config()
    prompt = f"""You are a query analyzer. From the user's natural language question, extract structured information for database querying.

User question: "{question}"

Respond with a single JSON object (no markdown, no code block) with exactly these keys:
- intent: one of "list", "aggregate", "count", "filter", "search", "describe"
- table_hints: list of likely database table names (e.g. orders, customers, products)
- column_hints: list of likely column names (e.g. order_date, amount, name)
- entity_hints: list of other relevant entities or concepts (e.g. "revenue", "customer")
- time_range: null or string like "last 7 days", "2024", "January"
- metrics: list of requested metrics (e.g. "count", "sum", "average", "total")
- filters: list of filter descriptions (e.g. "status = active", "amount > 100")

Output only the JSON object, nothing else."""

    response = client.models.generate_content(
        model=config.GENAI_MODEL,
        contents=prompt,
    )
    text = (response.text or "").strip()
    # Strip markdown code block if present
    if text.startswith("```"):
        text = re.sub(r"^```\w*\n?", "", text)
        text = re.sub(r"\n?```\s*$", "", text)
    try:
        data = json.loads(text)
        return ExtractedIntent(
            intent=data.get("intent", "list"),
            table_hints=data.get("table_hints", []) or [],
            column_hints=data.get("column_hints", []) or [],
            entity_hints=data.get("entity_hints", []) or [],
            time_range=data.get("time_range"),
            metrics=data.get("metrics", []) or [],
            filters=data.get("filters", []) or [],
        )
    except json.JSONDecodeError:
        return ExtractedIntent(
            intent="list",
            table_hints=[],
            column_hints=[],
            entity_hints=[],
            time_range=None,
            metrics=[],
            filters=[],
        )


def _dialect_rules(dialect: str) -> str:
    """Return SQL dialect rules for the target database."""
    rules = {
        "mysql": "MySQL: Use backticks for identifiers if needed. Use LIMIT for pagination. Date functions: DATE(), NOW(), CURDATE(). String concat: CONCAT().",
        "postgresql": "PostgreSQL: Use double quotes for identifiers if needed. Use LIMIT/OFFSET. Date: DATE(), NOW(), CURRENT_DATE. String concat: || or CONCAT().",
        "snowflake": "Snowflake: Use double quotes for identifiers. LIMIT. Date: CURRENT_DATE(), DATEADD(). Use :: for cast.",
        "bigquery": "BigQuery: Use backticks for project.dataset.table. Standard SQL. SAFE_CAST, DATE(), CURRENT_DATE().",
    }
    return rules.get(dialect.lower(), rules["mysql"])


def generate_sql(
    question: str,
    tables: list[dict],
    columns: list[dict],
    join_conditions: list[dict],
    dialect: str,
) -> str:
    """
    Generate read-only SQL using only the provided schema and join paths.
    Joins must come from join_conditions (FalkorDB); do not infer or hallucinate joins.
    """
    client = get_genai_client()
    config = Config()
    dialect = dialect or config.SQL_DIALECT

    schema_desc = "Tables:\n" + "\n".join(
        f"- {t.get('schema_name', '')}.{t.get('name', t.get('table_name', ''))}" for t in tables
    )
    columns_by_table: dict[str, list[dict]] = {}
    for c in columns:
        tname = c.get("table_name", "")
        if tname not in columns_by_table:
            columns_by_table[tname] = []
        columns_by_table[tname].append(c)
    cols_desc = "Columns (table_name.column_name: data_type):\n"
    for tname, cols in columns_by_table.items():
        for c in cols:
            cn = c.get("column_name", "")
            dt = c.get("data_type", "")
            cols_desc += f"  {tname}.{cn}: {dt}\n"

    joins_desc = "Allowed join conditions (use only these):\n"
    for j in join_conditions:
        joins_desc += f"  {j.get('from_table')}.{j.get('from_column')} = {j.get('to_table')}.{j.get('to_column')}\n"

    prompt = f"""You are a SQL expert. Generate a single read-only SQL query for the target database.

User question: "{question}"

{schema_desc}

{cols_desc}

{joins_desc}

Dialect: {_dialect_rules(dialect)}

Rules:
- Generate ONLY SELECT queries. No INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE.
- Use ONLY the tables and columns listed above.
- Use ONLY the allowed join conditions listed above; do not invent joins.
- Use table aliases if you join multiple tables (e.g. o for orders, c for customers).
- Return only the SQL query, no explanation. One query only."""

    response = client.models.generate_content(
        model=config.GENAI_MODEL,
        contents=prompt,
    )
    sql = (response.text or "").strip()
    if sql.startswith("```"):
        sql = re.sub(r"^```\w*\n?", "", sql)
        sql = re.sub(r"\n?```\s*$", "", sql)
    return sql.strip()
