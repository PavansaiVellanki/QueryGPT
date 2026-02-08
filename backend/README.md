# QueryGPT Backend

**One-line rule:** FalkorDB stores schema truth, the LLM generates SQL, and the database is the only source of real data.

## Overview

- **FalkorDB**: Stores only database _metadata_ (table names, column names, primary/foreign keys, join relationships). No row or transactional data.
- **Graph model**: Tables and columns are nodes; edges: `HAS_COLUMN`, `JOINS_WITH`, `BELONGS_TO_DOMAIN`.
- **NL → SQL**: User question → LLM extracts intent/entities → FalkorDB returns relevant tables, columns, and **explicit join paths** → LLM generates read-only SQL using only that schema and those joins → SQL is validated and executed on the source DB.
- **Results**: Returned as tabular data (and optional aggregates/charts). Not stored in FalkorDB; all data is live from the source database.
- **Logging**: User queries, generated SQL, success/failure, and optional feedback are logged for improvement.

## Setup

1. Install dependencies: `pip install -r requirements.txt`
2. Copy `.env` and set:
   - `GENAI_API_KEY`, `GENAI_MODEL` (e.g. `gemini-2.5-flash`)
   - `MYSQL_DB_*` for the source database
   - `FALKOR_DB_HOST`, `FALKOR_DB_PORT` (default 6379), `FALKOR_GRAPH_NAME` (default `schema`)
   - `SQL_DIALECT` (e.g. `mysql`, `postgresql`, `snowflake`, `bigquery`)
   - Optional: `MAX_QUERY_ROWS` to cap result size
3. Run FalkorDB (e.g. Docker: `docker run -p 6379:6379 falkordb/falkordb`).
4. Start API: `uvicorn main:app --reload` (from `backend/`).

## API

- **POST /ingest/schema** – Ingest schema metadata from the source DB into FalkorDB (metadata only).
- **POST /query** – Body: `{"question": "your natural language question"}`. Returns `success`, `data`, `columns`, `sql`, `error`, `message`.
- **POST /query/feedback** – Body: `{"question", "sql", "success", "feedback"}` to log feedback.

## Flow

1. **Ingest** (one-time or when schema changes): Extract metadata from MySQL (tables, columns, PKs, FKs) → write to FalkorDB graph.
2. **Query**: Question → LLM extracts entities → FalkorDB returns tables, columns, join conditions → LLM generates SQL → validate (read-only, schema) → execute on source DB → log and return results.
