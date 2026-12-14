import argparse, json, hashlib
from pathlib import Path
from urllib.parse import urlsplit
import requests
import pymupdf
from app.core.database import ROOT

BASE=ROOT/'data/official_corpus'
CATALOG=BASE/'source_catalog.json'
CACHE=BASE/'pdfs'
def allowed(url):
    u=urlsplit(url)
    return u.scheme=='https' and u.hostname in {'www.icmr.gov.in','icmr.gov.in'} and not u.username and not u.password

def pdf_info(path):
    with pymupdf.open(path, filetype="pdf") as doc:
        if not doc.is_pdf or doc.needs_pass or not len(doc): raise ValueError('Not a readable PDF')
        return len(doc)

def fetch(entry):
    url=entry['url']; out=CACHE/(hashlib.sha256(url.encode()).hexdigest()+'.pdf')
    if not allowed(url): raise ValueError('Non-ICMR URL')
    if not out.exists():
        with requests.get(url,stream=True,timeout=(15,60),allow_redirects=False) as r:
            if r.is_redirect: raise ValueError('Redirect: review source URL manually')
            r.raise_for_status()
            temp=out.with_suffix('.part')
            try:
                size=0
                with temp.open('wb') as f:
                    for chunk in r.iter_content(65536):
                        size+=len(chunk)
                        if size>150*1024*1024: raise ValueError('PDF exceeds 150 MB')
                        f.write(chunk)
                pdf_info(temp); temp.replace(out)
            finally: temp.unlink(missing_ok=True)
    digest=hashlib.sha256(out.read_bytes()).hexdigest()
    expected=entry.get('reference_sha256')
    return {**entry,'file':out.name,'sha256':digest,'pages':pdf_info(out),'status':'downloaded','reference_hash_matches':digest==expected if expected else None,'source_verified':False}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--list',action='store_true'); p.add_argument('--pilot',action='store_true'); p.add_argument('--all',action='store_true'); a=p.parse_args()
    entries=json.loads(CATALOG.read_text(encoding='utf-8'))
    print('Catalog entries:',len(entries))
    if a.list or not(a.pilot or a.all): return
    CACHE.mkdir(parents=True,exist_ok=True)
    report=BASE/'download_report.json'; existing={r['url']:r for r in json.loads(report.read_text(encoding='utf-8'))} if report.exists() else {}
    pilot={'Hypertension in Adults','Atrial Fibrillation','Epistaxis','ICMR Breast Cancer Consensus Guideline'}
    selected=entries if a.all else [e for e in entries if e['title'] in pilot or 'Type 2 Diabetes' in e['title']][:5]
    for e in selected:
        try: row=fetch(e)
        except Exception as exc: row={**e,'status':'failed','error':str(exc)}
        existing[e['url']]=row; print(e['title'],row['status'],flush=True)
        temp=report.with_suffix('.tmp'); temp.write_text(json.dumps(list(existing.values()),indent=2,ensure_ascii=False),encoding='utf-8'); temp.replace(report)
    print('Report:',report)
if __name__=='__main__': main()
