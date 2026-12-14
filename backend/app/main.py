from fastapi import FastAPI,HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel,Field
from app.core.database import Neo4jDatabase
from app.graph.stats import stats
from app.retrieval.search import retrieve
from app.services.source_selector import select
from app.services.answer_generator import generate_answer

app=FastAPI(title='ClinGraph AI',version='2.0',description='Research-only ICMR source locator; not a clinical decision system.')
app.add_middleware(CORSMiddleware,allow_origins=['http://localhost:5173','http://127.0.0.1:5173'],allow_methods=['GET','POST'],allow_headers=['Content-Type'])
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
@app.get('/api/stats')
def get_stats():
    with Neo4jDatabase() as db: return stats(db)
@app.post('/api/search')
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

@app.get('/api/graph/{evidence_id}')
def graph(evidence_id:str):
    with Neo4jDatabase() as db:
        result=db.query('MATCH (d:CGDocument {ready:true})-[:HAS_PAGE]->(p:CGPage)-[:HAS_EVIDENCE]->(e:CGEvidence {id:$id}) OPTIONAL MATCH (e)-[:MENTIONS_TERM]->(t:CGTerm) RETURN d.title AS title,p.number AS page,e.id AS id,collect(DISTINCT t.name)[0..12] AS terms',{'id':evidence_id})
    if not result: raise HTTPException(404,'Evidence not found')
    return result[0]
