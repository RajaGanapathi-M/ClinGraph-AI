import os,re,math
from app.core.text import terms,expand,normalize,rrf,title_match,intent,excerpt,INTENTS
from app.services.models import embed,rerank

PATH='(d:CGDocument {ready:true})-[:HAS_PAGE]->(p:CGPage)-[:HAS_EVIDENCE]->(e:CGEvidence)'

def retrieve(db,question,limit=5):
    query=expand(question); qterms=terms(query); mode=intent(question)
    empty=lambda reason,warnings=[]: dict(status='no_relevant_evidence',question=question,intent=mode,results=[],reason=reason,warnings=warnings,clinical_validation_completed=False)
    if not qterms or len(qterms)>40: return empty('No specific supported topic.')
    if len(question)>1000: return empty('Question too long.')
    # Title lookup is independent of passages so references do not outrank the source title.
    titles=db.query('MATCH (d:CGDocument {ready:true}) RETURN d.id AS id,d.title AS title,d.historical_source AS historical')
    frequency={w:sum(w in terms(t['title']) for t in titles) for w in qterms}
    focused=[]
    for t in titles:
        tt=terms(t['title']); overlap=qterms&tt
        if not overlap: continue
        coverage=len(overlap)/max(1,len(tt))
        if (coverage>=0.5 and any(frequency[w]<=max(3,len(titles)*0.12) for w in overlap)):
            focused.append((t['id'],coverage,len(overlap)))
    focused.sort(key=lambda x:(x[1],x[2]),reverse=True)
    docids=[x[0] for x in focused[:12]]
    lucene=' OR '.join('"'+w+'"' for w in sorted(qterms) if re.fullmatch(r'\w+',w))
    if not lucene: return empty('No searchable terms.')
    kw=db.query('CALL db.index.fulltext.queryNodes("cg_fulltext",$q) YIELD node,score MATCH (d:CGDocument {ready:true})-[:HAS_PAGE]->(:CGPage)-[:HAS_EVIDENCE]->(node) RETURN node.id AS id,score ORDER BY score DESC LIMIT 100',{'q':lucene})
    graph=db.query('MATCH (t:CGTerm) WHERE t.name IN $terms MATCH (t)<-[:MENTIONS_TERM]-(e:CGEvidence)<-[:HAS_EVIDENCE]-(:CGPage)<-[:HAS_PAGE]-(d:CGDocument {ready:true}) RETURN e.id AS id,count(DISTINCT t) AS score ORDER BY score DESC,e.id LIMIT 100',{'terms':sorted(qterms)})
    concepts=db.query('MATCH (c:CGConcept) WHERE c.normalized_name IN $terms MATCH (c)<-[:REFERS_TO]-(:CGMention)<-[:CONTAINS_MENTION]-(e:CGEvidence)<-[:HAS_EVIDENCE]-(:CGPage)<-[:HAS_PAGE]-(:CGDocument {ready:true}) RETURN e.id AS id,count(DISTINCT c) AS score ORDER BY score DESC LIMIT 100',{'terms':sorted(qterms)})
    vec=[]; warnings=[]
    if os.getenv('ENABLE_VECTOR','1')=='1':
        try:
            if db.query('MATCH (e:CGEvidence) WHERE e.embedding IS NOT NULL RETURN count(e) AS n')[0]['n']:
                v=embed([question],query=True)[0]
                vec=db.query('CALL db.index.vector.queryNodes("cg_vector",100,$v) YIELD node,score MATCH (:CGDocument {ready:true})-[:HAS_PAGE]->(:CGPage)-[:HAS_EVIDENCE]->(node) RETURN node.id AS id,score ORDER BY score DESC',{'v':v})
            else: warnings.append('Vector index has no embeddings; lexical and graph retrieval used.')
        except Exception as exc: warnings.append('Vector retrieval unavailable; lexical and graph retrieval used ('+type(exc).__name__+').')
    groups={'keyword':kw,'graph':graph,'concept':concepts,'vector':vec}
    fused=rrf([[r['id'] for r in g] for g in groups.values()])
    # Retrieve all title-matched pages as additional candidates, not just one chunk per page.
    rows=db.query('MATCH '+PATH+' WHERE e.id IN $ids OR d.id IN $docs RETURN d.id AS document_id,d.title AS title,d.url AS source_url,d.source_kind AS source_kind,d.source_verified AS source_verified,d.reference_hash_matches AS reference_hash_matches,d.historical_source AS historical_source,d.extraction_mode AS extraction_mode,p.number AS page,e.id AS id,e.text AS text,e.bbox AS bbox,e.section AS section,e.noise AS noise',{'ids':list(fused),'docs':docids})
    scored=[]
    for row in rows:
        if row['noise']: continue
        body=terms(row['text']); title_terms=terms(row['title']); overlap=qterms&(body|title_terms)
        strong=qterms&title_terms; weighted=sum(1+math.log((1+len(titles))/(1+frequency[w])) for w in overlap)
        if not overlap: continue
        # For unseen titles require more than one substantive matched term; no vector-only answers.
        if row['document_id'] not in docids and (len(overlap)<2 or not strong): continue
        if row['document_id'] not in docids and len(overlap)/len(qterms)<0.4: continue
        title_score=title_match(question,row['title']); hit=len(qterms&body)
        if not hit and mode!='lookup': continue
        section_hit=mode in INTENTS and bool(re.search(INTENTS[mode],(row['section'] or '')+' '+row['text'],re.I))
        row['rank_score']=4*title_score+weighted*0.18+hit*0.12+fused.get(row['id'],0)*12+(0.25 if section_hit else 0)-(0.5 if row['historical_source'] else 0)
        row['methods']=[name for name,g in groups.items() if any(r['id']==row['id'] for r in g)]
        if row['document_id'] in docids: row['methods'].append('title')
        scored.append(row)
    scored.sort(key=lambda r:(-r['rank_score'],r['id']))
    shortlisted=scored[:40]
    if shortlisted and os.getenv('ENABLE_RERANKER','1')=='1':
        try:
            logits=rerank(question,[r['title']+'\n'+r['text'] for r in shortlisted])
            for r,s in zip(shortlisted,logits):
                r['cross_encoder_score']=round(s,5); r['rank_score']+=0.6*math.tanh(s/5)
        except Exception as exc: warnings.append('Cross-encoder unavailable ('+type(exc).__name__+').')
    shortlisted.sort(key=lambda r:(-r['rank_score'],r['id']))
    out=[]; seen=set()
    for r in shortlisted:
        if r['document_id'] in seen: continue
        seen.add(r['document_id']); url=r['source_url']; page=r['page']
        out.append({k:v for k,v in r.items() if k not in ('text','noise')} | {'excerpt':excerpt(r['text'],question),'citation':f'{url.split("#")[0]}#page={page}' if url and url.startswith('https://www.icmr.gov.in/') else None,'rank_score':round(r['rank_score'],5)})
        if len(out)>=limit: break
    if not out: return empty('No evidence meets baseline lexical relevance criteria.',warnings)
    return dict(status='success',question=question,intent=mode,results=out,warnings=warnings,clinical_validation_completed=False,reason='Ranked source lookup; not a clinical recommendation.')
