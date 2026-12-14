"""Optional source-grounded PyTorch NER. No inferred treatment relationships."""
from app.core.database import Neo4jDatabase
from app.core.text import normalize,key
MODEL='d4data/biomedical-ner-all'
TYPES={'Disease_disorder','Sign_symptom','Diagnostic_procedure','Medication','Therapeutic_procedure','Biological_structure','Clinical_event'}

def main():
    from transformers import pipeline
    ner=pipeline('token-classification',model=MODEL,aggregation_strategy='simple',device=-1,stride=64,model_kwargs={'use_safetensors':True})
    with Neo4jDatabase() as db:
        rows=db.query('MATCH (:CGDocument {ready:true})-[:HAS_PAGE]->(:CGPage)-[:HAS_EVIDENCE]->(e:CGEvidence) WHERE coalesce(e.ner_model,\'\')<>$model RETURN e.id AS id,e.text AS text ORDER BY e.id',{'model':MODEL})
        for i,row in enumerate(rows,1):
            mentions=[]
            for m in ner(row['text']):
                typ=m['entity_group']; start,end=int(m['start']),int(m['end']); name=row['text'][start:end].strip(); norm=normalize(name)
                if typ not in TYPES or float(m['score'])<0.85 or len(norm)<3: continue
                mentions.append(dict(id='concept:'+key(typ,norm),name=name,normalized_name=norm,entity_type=typ,kind='ClinicalConcept',mention_id='mention:'+key(row['id'],start,end,typ),start=start,end=end,confidence=float(m['score'])))
            db.query('''MATCH (e:CGEvidence {id:$id}) UNWIND $rows AS r MERGE (c:CGNode:CGConcept {id:r.id}) SET c.name=r.name,c.normalized_name=r.normalized_name,c.entity_type=r.entity_type,c.kind=r.kind,c.clinically_validated=false MERGE (m:CGNode:CGMention {id:r.mention_id}) SET m.kind='EntityMention',m.start=r.start,m.end=r.end,m.confidence=r.confidence MERGE (e)-[:CONTAINS_MENTION]->(m) MERGE (m)-[:REFERS_TO]->(c)''',{'id':row['id'],'rows':mentions})
            db.query('MATCH (e:CGEvidence {id:$id}) SET e.ner_model=$model',{'id':row['id'],'model':MODEL})
            if i%100==0 or i==len(rows): print(f'NER {i}/{len(rows)}',flush=True)
if __name__=='__main__': main()
