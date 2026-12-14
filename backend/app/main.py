
import os
import secrets

from collections import deque
from threading import Lock
from time import monotonic

from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.core.database import Neo4jDatabase
from app.graph.stats import stats
from app.retrieval.search import retrieve
from app.services.answer_generator import generate_answer


# ==========================================
# FASTAPI APPLICATION
# ==========================================

app = FastAPI(
    title="ClinGraph AI",
    version="2.0",
    description=(
        "Research-only ICMR source locator; "
        "not a clinical decision system."
    )
)


# ==========================================
# CORS CONFIGURATION
# ==========================================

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


# ==========================================
# PUBLIC DEMO AND SECURITY CONFIGURATION
# ==========================================

DEMO_ACCESS_TOKEN = os.getenv("DEMO_ACCESS_TOKEN", "").strip()

PUBLIC_DEMO = os.getenv(
    "PUBLIC_DEMO", "0"
).strip() == "1"

print(
    f"PUBLIC_DEMO active: {PUBLIC_DEMO}",
    flush=True
)

request_times = deque()
request_lock = Lock()

RATE_LIMIT = 60
RATE_LIMIT_WINDOW = 60


# Require token only for private Render deployment

if (
    os.getenv("RENDER")
    and not PUBLIC_DEMO
    and not DEMO_ACCESS_TOKEN
):
    raise RuntimeError("DEMO_ACCESS_TOKEN is required")


# ==========================================
# API ACCESS AND RATE LIMITING
# ==========================================

def verify_demo_access(
    token: str = Header(default="", alias="X-Demo-Token")
):

    # Public mode: no token required

    if PUBLIC_DEMO:

        now = monotonic()

        with request_lock:

            while (
                request_times
                and now - request_times[0] >= RATE_LIMIT_WINDOW
            ):
                request_times.popleft()

            if len(request_times) >= RATE_LIMIT:
                raise HTTPException(
                    status_code=429,
                    detail="Too many requests. Try again later.",
                    headers={"Retry-After": "60"}
                )

            request_times.append(now)

        return

    # Private mode: validate access token

    if DEMO_ACCESS_TOKEN:

        if not secrets.compare_digest(
            token.encode(),
            DEMO_ACCESS_TOKEN.encode()
        ):
            raise HTTPException(
                status_code=401,
                detail="Invalid demo access token"
            )


# ==========================================
# REQUEST MODEL
# ==========================================

class Question(BaseModel):

    question: str = Field(
        min_length=3,
        max_length=1000
    )

    limit: int = Field(
        default=5,
        ge=1,
        le=10
    )

    use_llm: bool = True


# ==========================================
# HEALTH CHECK ENDPOINT
# ==========================================

@app.get("/api/health")
def health():

    try:

        with Neo4jDatabase() as db:
            db.query("RETURN 1 AS ok")

        return {"status": "ok"}

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Neo4j unavailable; check database configuration"
        )


# ==========================================
# GRAPH STATISTICS ENDPOINT
# ==========================================

@app.get(
    "/api/stats",
    dependencies=[Depends(verify_demo_access)]
)
def get_stats():

    with Neo4jDatabase() as db:
        return stats(db)


# ==========================================
# CLINICAL GUIDELINE SEARCH ENDPOINT
# ==========================================

@app.post(
    "/api/search",
    dependencies=[Depends(verify_demo_access)]
)
def search(req: Question):

    # Step 1: Retrieve relevant ICMR evidence

    with Neo4jDatabase() as db:

        result = retrieve(
            db,
            req.question,
            req.limit
        )

    # Step 2: Optional LLM generation
    # Public demo remains source-retrieval only

    if req.use_llm and not PUBLIC_DEMO:
        result = generate_answer(result)

    return result


# ==========================================
# KNOWLEDGE GRAPH ENDPOINT
# ==========================================

@app.get(
    "/api/graph/{evidence_id}",
    dependencies=[Depends(verify_demo_access)]
)
def graph(evidence_id: str):

    query = """
        MATCH (d:CGDocument {ready:true})
        -[:HAS_PAGE]->(p:CGPage)
        -[:HAS_EVIDENCE]->(e:CGEvidence {id:$id})

        OPTIONAL MATCH
        (e)-[:MENTIONS_TERM]->(t:CGTerm)

        RETURN
            d.title AS title,
            p.number AS page,
            e.id AS id,
            collect(DISTINCT t.name)[0..12] AS terms
    """

    with Neo4jDatabase() as db:

        result = db.query(
            query,
            {"id": evidence_id}
        )

    if not result:

        raise HTTPException(
            status_code=404,
            detail="Evidence not found"
        )

    return result[0]
