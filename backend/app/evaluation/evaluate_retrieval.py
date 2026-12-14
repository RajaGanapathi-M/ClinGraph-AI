import json,time,argparse
from pathlib import Path
from app.core.database import ROOT,Neo4jDatabase
from app.core.text import normalize
from app.retrieval.search import retrieve

def main():
    p=argparse.ArgumentParser(); p.add_argument('--benchmark',type=Path,default=ROOT/'data/official_corpus/regression.json'); a=p.parse_args()
    tests=json.loads(a.benchmark.read_text(encoding='utf-8')); report=[]
    with Neo4jDatabase() as db:
        for case in tests:
            start=time.perf_counter(); result=retrieve(db,case['question'],5); ms=(time.perf_counter()-start)*1000
            actual=[r['title'] for r in result['results']]; target=case['expected_title']; rank=next((i for i,t in enumerate(actual,1) if target and normalize(t)==normalize(target)),None)
            report.append(dict(question=case['question'],expected_title=target,returned=actual,rank=rank,abstained=not actual,latency_ms=round(ms,2)))
            print(case['question'],rank or ('abstained' if not actual else 'miss'),flush=True)
    inside=[r for r in report if r['expected_title']]; outside=[r for r in report if not r['expected_title']]; n=len(inside)
    summary=dict(in_scope=n,out_of_scope=len(outside),top1=sum(r['rank']==1 for r in inside)/max(1,n),top5=sum(r['rank'] is not None for r in inside)/max(1,n),mrr5=sum(1/r['rank'] for r in inside if r['rank'])/max(1,n),abstention_rate=sum(r['abstained'] for r in outside)/max(1,len(outside)),mean_latency_ms=sum(r['latency_ms'] for r in report)/max(1,len(report)),clinical_accuracy_measured=False,benchmark_type='regression (not independent clinical validation)',cases=report)
    path=ROOT/'data/graph/evaluation_report.json'; path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(summary,indent=2),encoding='utf-8'); print(json.dumps({k:v for k,v in summary.items() if k!='cases'},indent=2))
if __name__=='__main__': main()
