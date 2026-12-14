from app.core.database import Neo4jDatabase
from app.services.models import embed,BGE
from app.graph.schema import setup
from app.graph.stats import stats
import json

def main():
    with Neo4jDatabase() as db:
        setup(db)
        rows=db.query('MATCH (:CGDocument {ready:true})-[:HAS_PAGE]->(:CGPage)-[:HAS_EVIDENCE]->(e:CGEvidence) WHERE e.embedding IS NULL OR coalesce(e.embedding_model,\'\')<>$model OR size(e.embedding)<>384 RETURN e.id AS id,e.text AS text,e.title AS title ORDER BY e.id',{'model':BGE})
        for i in range(0,len(rows),8):
            batch=rows[i:i+8]; vecs=embed([r['title']+'\n'+r['text'] for r in batch])
            updated=db.query('UNWIND $rows AS r MATCH (e:CGEvidence {id:r.id}) SET e.embedding=r.vector,e.embedding_model=$model RETURN count(e) AS n',{'rows':[{'id':r['id'],'vector':v} for r,v in zip(batch,vecs)],'model':BGE})[0]['n']
            if updated!=len(batch): raise RuntimeError('Write count mismatch')
            if i%80==0 or i+8>=len(rows): print(f'Embedded {min(i+8,len(rows))}/{len(rows)}',flush=True)
        print(json.dumps(stats(db),indent=2))
if __name__=='__main__': main()
