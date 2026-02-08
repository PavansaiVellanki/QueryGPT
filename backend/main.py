"""
QueryGPT: FalkorDB stores schema truth, LLM generates SQL, database is the only source of real data.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import ingest, query

app = FastAPI(
    title="QueryGPT",
    description="Natural language to SQL: schema in FalkorDB, SQL by LLM, data from source DB only.",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(ingest.router)
app.include_router(query.router)


@app.get("/")
def root():
    return {"rule": "FalkorDB stores schema truth, the LLM generates SQL, and the database is the only source of real data."}


@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="localhost", port=8000, reload=True)
