import re, unicodedata, hashlib

STOP = set('a an the and or in on of for to with is are was were be been it its this that these those by from as at if can could should would will what which where when how who why does do did tell me find about icmr standard treatment workflow workflows guideline guidelines guidance clinical patient patients management approach recommend recommends recommended discuss discusses covers cover describe source pdf please adult adults use using initial evaluation diagnosis diagnostic assessment assessed assess investigation investigations screening treatment follow up'.split())
ALIASES = {'high blood pressure':'hypertension', 'afib':'atrial fibrillation', 'a fib':'atrial fibrillation', 'nosebleeds':'epistaxis', 'nosebleed':'epistaxis', 'nose bleeding':'epistaxis', 't2dm':'type 2 diabetes mellitus', 't1dm':'type 1 diabetes mellitus', 'ckd':'chronic kidney disease', 'aki':'acute kidney injury', 'copd':'chronic obstructive pulmonary disease', 'uti':'urinary tract infection', 'gerd':'gastroesophageal reflux disease', 'tb':'tuberculosis', 'pph':'post partum haemorrhage', 'postpartum hemorrhage':'post partum haemorrhage', 'postpartum haemorrhage':'post partum haemorrhage', 'pediatric':'paediatric', 'febrile child':'fever in children', 'heart attack':'myocardial infarction', 'bp':'blood pressure'}
NOISE = re.compile(r'these broad guidelines are advisory|no indemnity|kindly visit|copyright|©|^\s*references\s*:?\s*$|\bdoi\s*:|\bpmid\s*:', re.I)
INTENTS = {'diagnosis':r'\b(diagnos\w*|assess\w*|evaluat\w*|investigat\w*|workup|examin\w*)\b', 'screening':r'\b(screen\w*)\b', 'management':r'\b(manag\w*|treat\w*|approach)\b', 'follow_up':r'\b(follow[ -]?up|monitor\w*)\b'}
def normalize(s):
    return ' '.join(re.findall(r'[^\W_]+', unicodedata.normalize('NFKC',s).casefold(), re.UNICODE))
def expand(s):
    s=normalize(s)
    for alias, canonical in sorted(ALIASES.items(),key=lambda x:-len(x[0])):
        s=re.sub(r'(?<!\w)'+re.escape(alias)+r'(?!\w)',canonical,s)
    return s
def terms(s):
    return {w for w in expand(s).split() if w not in STOP and len(w)>1}
def intent(s):
    return next((k for k,v in INTENTS.items() if re.search(v,s,re.I)), 'lookup')
def key(*parts):
    return hashlib.sha256('\x1f'.join(map(str,parts)).encode()).hexdigest()
def clean(s):
    return '\n'.join(' '.join(line.split()) for line in s.splitlines() if line.strip())
def excerpt(s, query, limit=24):
    words=s.split(); q=terms(query)
    if len(words)<=limit: return ' '.join(words)
    starts=range(len(words)-limit+1)
    best=max(starts,key=lambda i:len(terms(' '.join(words[i:i+limit])) & q))
    return ('… ' if best else '')+' '.join(words[best:best+limit])+(' …' if best+limit<len(words) else '')
def title_match(query,title):
    a,b=terms(query),terms(title)
    return len(a&b)/max(1,len(b))
def rrf(groups,k=60):
    out={}
    for group in groups:
        for rank,id_ in enumerate(dict.fromkeys(group),1): out[id_]=out.get(id_,0)+1/(k+rank)
    return out
