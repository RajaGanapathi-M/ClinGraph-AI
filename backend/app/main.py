import os
import secrets
from fastapi import Header, Depends
from fastapi import FastAPI,HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel,Field
from app.core.database import Neo4jDatabase
from app.graph.stats import stats
from app.retrieval.search import retrieve
from app.services.source_selector import select
from app.services.answer_generator import generate_answer


app=FastAPI(title='ClinGraph AI',version='2.0',description='Research-only ICMR source locator; not a clinical decision system.')
allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173"
]

frontend_url = os.getenv("FRONTEND_URL", "").strip()

if frontend_url:
    allowed_origins.append(frontend_url.rstrip("/"))

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Demo-Token"]
)


DEMO_ACCESS_TOKEN = os.getenv("DEMO_ACCESS_TOKEN", "")
from collections import deque
from threading import Lock
from time import monotonic

DEMO_ACCESS_TOKEN = os.getenv("DEMO_ACCESS_TOKEN", "")
PUBLIC_DEMO = os.getenv(
    "PUBLIC_DEMO", "0"
).strip() == "1"

print(f"PUBLIC_DEMO active: {PUBLIC_DEMO}", flush=True)
request_times = deque()
request_lock = Lock()

if os.getenv("RENDER") and not PUBLIC_DEMO and not DEMO_ACCESS_TOKEN:
    raise RuntimeError("DEMO_ACCESS_TOKEN is required")


def verify_demo_access(
    token: str = Header(default="", alias="X-Demo-Token")
):
    if PUBLIC_DEMO:
        now = monotonic()

        with request_lock:
            while request_times and now - request_times[0] >= 60:
                request_times.popleft()

            if len(request_times) >= 60:
                raise HTTPException(
                    status_code=429,
                    detail="Too many requests. Try again later."
                )

            request_times.append(now)

        return

    if DEMO_ACCESS_TOKEN:
        if not secrets.compare_digest(
            token.encode(),
            DEMO_ACCESS_TOKEN.encode()
        ):
            raise HTTPException(
                status_code=401,
                detail="Invalid demo access token"
            )
if os.getenv("RENDER") and not DEMO_ACCESS_TOKEN:
    raise RuntimeError("DEMO_ACCESS_TOKEN is required")


def verify_demo_access(
    token: str = Header(default="", alias="X-Demo-Token")
):
    if DEMO_ACCESS_TOKEN:
        if not secrets.compare_digest(
            token.encode(),
            DEMO_ACCESS_TOKEN.encode()
        ):
            raise HTTPException(
                status_code=401,
                detail="Invalid demo access token"
            )
class Question(BaseModel):
    question:str=Field(min_length=3,max_length=1000)
    limit:int=Field(default=5,ge=1,le=10)
    use_llm:bool=True
@app.get('/api/health')
def health():
    try:
        with Neo4jDatabase() as db: db.query('RETURN 1 AS ok')
        return {'status':'ok'}
    except Exception: raise HTTPException(503,'Neo4j unavailable; check local configuration')
@app.get('/api/stats', dependencies=[Depends(verify_demo_access)])
def get_stats():
    with Neo4jDatabase() as db: return stats(db)
@app.post('/api/search', dependencies=[Depends(verify_demo_access)])
def search(req: Question):

    # Step 1: Retrieve relevant ICMR guidelines
    with Neo4jDatabase() as db:
        result = retrieve(
            db,
            req.question,
            req.limit
        )

    # Step 2: Generate evidence-grounded answer
    # GraphRAG evidence is retained if the LLM fails
    if req.use_llm:
        result = generate_answer(result)

    return result

@app.get('/api/graph/{evidence_id}', dependencies=[Depends(verify_demo_access)])
def graph(evidence_id:str):
    with Neo4jDatabase() as db:
        result=db.query('MATCH (d:CGDocument {ready:true})-[:HAS_PAGE]->(p:CGPage)-[:HAS_EVIDENCE]->(e:CGEvidence {id:$id}) OPTIONAL MATCH (e)-[:MENTIONS_TERM]->(t:CGTerm) RETURN d.title AS title,p.number AS page,e.id AS id,collect(DISTINCT t.name)[0..12] AS terms',{'id':evidence_id})
    if not result: raise HTTPException(404,'Evidence not found')
    return result[0]
