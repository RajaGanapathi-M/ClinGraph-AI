from app.core.database import Neo4jDatabase
import json

def stats(db):
    counts={r['kind']:r['n'] for r in db.query('MATCH (n:CGNode) RETURN n.kind AS kind,count(n) AS n')}
    edges=db.query('MATCH (:CGNode)-[r]->(:CGNode) RETURN count(r) AS n')[0]['n']
    structural=sum(counts.get(k,0) for k in ('Document','Page','EvidenceChunk'))
    ready=db.query('MATCH (d:CGDocument {ready:true}) RETURN count(d) AS n,collect(DISTINCT d.source_kind) AS kinds')[0]
    incomplete=db.query('MATCH (d:CGDocument) WHERE coalesce(d.ready,false)=false RETURN count(d) AS n')[0]['n']
    orphan=db.query('MATCH (n:CGNode) WHERE NOT (n)--() RETURN count(n) AS n')[0]['n']
    embedded=db.query('MATCH (e:CGEvidence) WHERE size(e.embedding)=384 RETURN count(e) AS n')[0]['n']
    return dict(counts=counts,total_nodes=sum(counts.values()),structural_nodes=structural,total_relationships=edges,ready_documents=ready['n'],source_kinds=ready['kinds'],incomplete_documents=incomplete,orphan_nodes=orphan,embedded_chunks=embedded,node_target_met=structural>14000 and incomplete==0 and ready['n']>0,clinical_validation_completed=False)
if __name__=='__main__':
    with Neo4jDatabase() as db: print(json.dumps(stats(db),indent=2))
