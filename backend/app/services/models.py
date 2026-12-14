import os
from functools import lru_cache
BGE='BAAI/bge-small-en-v1.5'
RERANK='cross-encoder/ms-marco-MiniLM-L6-v2'
@lru_cache(maxsize=2)
def load(model,classification=False):
    import torch
    from transformers import AutoTokenizer,AutoModel,AutoModelForSequenceClassification
    torch.set_num_threads(min(4,os.cpu_count() or 1))
    tokenizer=AutoTokenizer.from_pretrained(model)
    cls=AutoModelForSequenceClassification if classification else AutoModel
    net=cls.from_pretrained(model,use_safetensors=True).eval()
    return tokenizer,net

def embed(texts,query=False):
    import torch
    import torch.nn.functional as F
    tokenizer,net=load(BGE)
    if query: texts=['Represent this sentence for searching relevant passages: '+t for t in texts]
    with torch.inference_mode():
        enc=tokenizer(texts,padding=True,truncation=True,max_length=512,return_tensors='pt')
        v=F.normalize(net(**enc).last_hidden_state[:,0],p=2,dim=1)
        if v.shape[1]!=384 or not torch.isfinite(v).all(): raise ValueError('Invalid embeddings')
        return v.tolist()

def rerank(question,texts):
    import torch
    tokenizer,net=load(RERANK,True); scores=[]
    with torch.inference_mode():
        for i in range(0,len(texts),8):
            batch=texts[i:i+8]
            enc=tokenizer([question]*len(batch),batch,padding=True,truncation=True,max_length=512,return_tensors='pt')
            v=net(**enc).logits.reshape(-1)
            if len(v)!=len(batch) or not torch.isfinite(v).all(): raise ValueError('Invalid reranker output')
            scores.extend(v.tolist())
    return scores
