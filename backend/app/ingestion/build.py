import argparse,json,hashlib,sqlite3,tempfile,zipfile
from pathlib import Path
from collections import defaultdict
from contextlib import contextmanager,closing
import pymupdf
from app.core.database import ROOT,Neo4jDatabase
from app.core.text import key,terms,clean,NOISE,normalize
from app.graph.schema import setup
from app.graph.stats import stats
BASE=ROOT/'data/official_corpus'

@contextmanager
def reference_db(path):
    with tempfile.TemporaryDirectory() as td:
        if path.suffix.lower()=='.zip':
            with zipfile.ZipFile(path) as z:
                names=[n for n in z.namelist() if Path(n).name=='clinical.sqlite3']
                if len(names)!=1: raise ValueError('Expected exactly one clinical.sqlite3')
                target=Path(td)/'clinical.sqlite3'
                with z.open(names[0]) as src,target.open('wb') as dst:
                    import shutil
                    shutil.copyfileobj(src,dst)
        else: target=path
        with closing(sqlite3.connect(target.resolve().as_uri()+'?mode=ro',uri=True)) as db:
            db.row_factory=sqlite3.Row
            if db.execute('PRAGMA quick_check').fetchone()[0]!='ok' or db.execute('PRAGMA foreign_key_check').fetchone(): raise ValueError('Reference database integrity failed')
            yield db

def reference_documents(db):
    catalog={r['url']:r for r in json.loads((BASE/'source_catalog.json').read_text(encoding='utf-8'))}
    for d in db.execute('SELECT d.*, n.label AS title FROM document d JOIN node n ON n.id=d.id ORDER BY d.id'):
        meta=catalog.get(d['url'],{})
        doc=dict(title=d['title'],url=d['url'],source_kind=d['kind'],catalog=d['catalog'],sha256=d['sha256'],page_count=d['page_count'],source_verified=False,reference_hash_matches=meta.get('reference_sha256')==d['sha256'],historical_source=meta.get('historical_source',False),extraction_mode='reference_sqlite')
        pages=[]
        for p in db.execute("SELECT p.* FROM page p JOIN edge x ON x.dst=p.id WHERE x.src=? AND x.rel='HAS_PAGE' ORDER BY p.number",(d['id'],)):
            blocks=[dict(text=e['body'],bbox=json.loads(e['bbox']),ordinal=e['ordinal'],part=0,section='',noise=bool(NOISE.search(e['body']))) for e in db.execute("SELECT e.* FROM evidence e JOIN edge x ON x.dst=e.id WHERE x.src=? AND x.rel='HAS_EVIDENCE' ORDER BY e.ordinal",(p['id'],))]
            if blocks: pages.append(dict(number=p['number'],blocks=blocks))
        yield doc,pages

def local_documents():
    report=json.loads((BASE/'download_report.json').read_text(encoding='utf-8'))
    for d in report:
        if d['status']!='downloaded': continue
        path=BASE/'pdfs'/Path(d['file']).name
        if hashlib.sha256(path.read_bytes()).hexdigest()!=d['sha256']: raise ValueError(f'Hash changed: {path}')
        pages=[]
        with pymupdf.open(path) as pdf:
            for i,p in enumerate(pdf,1):
                blocks=[]; section=''
                for ordinal,b in enumerate(p.get_text('blocks',sort=True),1):
                    if b[6]!=0: continue
                    text=clean(b[4]); words=text.split()
                    if len(words)<=12 and text.isupper() and len(terms(text))>=2 and not NOISE.search(text): section=text
                    if len(terms(text))<3: continue
                    for part,start in enumerate(range(0,len(words),120)):
                        passage=' '.join(words[start:start+150])
                        if len(terms(passage))<3: continue
                        blocks.append(dict(text=passage,bbox=[float(x) for x in b[:4]],ordinal=ordinal,part=part,section=section,noise=bool(NOISE.search(passage))))
                        if start+150>=len(words): break
                # Retain image-only pages as provenance but never invent evidence.
                pages.append(dict(number=i,blocks=blocks))
        yield dict(title=d['title'],url=d['url'],source_kind=d['kind'],catalog=d['catalog'],sha256=d['sha256'],page_count=d['pages'],source_verified=False,reference_hash_matches=d.get('reference_hash_matches'),historical_source=d.get('historical_source',False),extraction_mode='local_pdf'),pages

def prepare(doc,pages):
    did='doc:'+doc['sha256']; nodes=[]; evidence=[]
    for p in pages:
        pid='page:'+key(did,p['number']); nodes.append(dict(id=pid,kind='Page',number=p['number'],requires_review=not bool(p['blocks'])))
        for b in p['blocks']:
            eid='evidence:'+key(pid,b['ordinal'],b['part'],b['text'])
            evidence.append(dict(**b,id=eid,kind='EvidenceChunk',page_id=pid,title=doc['title'],terms=sorted(terms(b['text']))))
    return did,nodes,evidence

def ingest_document(db,doc,pages):
    did,ps,es=prepare(doc,pages)
    if not es: return False
    existing=db.query('MATCH (d:CGDocument {id:$id}) RETURN d.ready AS ready,d.extraction_mode AS mode,d.url AS url',{'id':did})
    if existing:
        if existing[0]['mode']!=doc['extraction_mode']: raise ValueError('Do not mix reference and local extraction for the same PDF. Use a separate database or keep the existing extraction.')
        if existing[0]['ready']: return False
    # Resume same deterministic IDs. A document is invisible to retrieval until completed.
    db.query('MERGE (d:CGNode:CGDocument {id:$id}) SET d += $props, d.kind="Document",d.ready=false',{'id':did,'props':doc})
    db.query('UNWIND $rows AS r MATCH (d:CGDocument {id:$id}) MERGE (p:CGNode:CGPage {id:r.id}) SET p += r MERGE (d)-[:HAS_PAGE]->(p)',{'rows':ps,'id':did})
    for i in range(0,len(es),100):
        batch=es[i:i+100]
        db.query('''UNWIND $rows AS r MATCH (p:CGPage {id:r.page_id}) MERGE (e:CGNode:CGEvidence {id:r.id}) SET e += r MERGE (p)-[:HAS_EVIDENCE]->(e) WITH e,r UNWIND r.terms AS term MERGE (t:CGNode:CGTerm {id:'term:'+term}) SET t.kind='LexicalTerm',t.name=term MERGE (e)-[:MENTIONS_TERM]->(t)''',{'rows':batch})
    actual=db.query('MATCH (d:CGDocument {id:$id})-[:HAS_PAGE]->(p:CGPage) OPTIONAL MATCH (p)-[:HAS_EVIDENCE]->(e:CGEvidence) RETURN count(DISTINCT p) AS pages,count(DISTINCT e) AS evidence',{'id':did})[0]
    if actual != {'pages':len(ps),'evidence':len(es)}: raise RuntimeError(f'Count mismatch {actual}')
    db.query('MATCH (d:CGDocument {id:$id}) SET d.ready=true',{'id':did})
    return True

def run(documents):
    with Neo4jDatabase() as db:
        setup(db)
        for doc,pages in documents:
            print(doc['title'], 'ingested' if ingest_document(db,doc,pages) else 'skipped (duplicate or no evidence)',flush=True)
        report=stats(db)
        out=ROOT/'data/graph'; out.mkdir(parents=True,exist_ok=True)
        (out/'ingestion_summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps(report,indent=2))

def main():
    p=argparse.ArgumentParser(); p.add_argument('--reference',type=Path); a=p.parse_args()
    if a.reference:
        with reference_db(a.reference) as db: run(reference_documents(db))
    else: run(local_documents())
if __name__=='__main__': main()
