import os, sqlite3, json, hashlib, hmac, secrets, time, threading, pickle
from pathlib import Path
from contextlib import contextmanager
from typing import Literal, Annotated
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ConfigDict
from .ml import benchmark, topology
import numpy as np
ROOT=Path(__file__).parent
app=FastAPI(title='AISX SystemsIQ',version='1.0.0')
lock=threading.Lock()
def dbpath(): return os.environ.get('SYSTEMSIQ_DB','data/systemsiq.db')
@contextmanager
def db():
    p=Path(dbpath()); p.parent.mkdir(parents=True,exist_ok=True); c=sqlite3.connect(p,timeout=30); c.row_factory=sqlite3.Row
    try:
        c.execute('PRAGMA journal_mode=WAL'); c.execute('CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY,kind TEXT,body TEXT)'); c.execute('CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY,body TEXT,hash TEXT)'); c.execute('CREATE TABLE IF NOT EXISTS artifacts(id TEXT PRIMARY KEY,blob BLOB,signature TEXT)'); c.commit(); c.execute('BEGIN IMMEDIATE'); yield c; c.commit()
    except: c.rollback(); raise
    finally:c.close()
def auth(authorization:str=Header(default='')):
    if not authorization.startswith('Bearer '):raise HTTPException(401,'Bearer required')
    token=authorization.removeprefix('Bearer ')
    for role in ['admin','engineer','reviewer','viewer']:
        expected=os.environ.get('SYSTEMSIQ_'+role.upper()+'_TOKEN','')
        if len(expected)>=32 and hmac.compare_digest(token,expected):return role
    raise HTTPException(401,'Invalid credentials')
def allow(*roles):
    def check(role=Depends(auth)):
        if role not in roles:raise HTTPException(403,'Role not authorized')
        return role
    return check
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def put(c,kind,body,ident=None):
    ident=ident or secrets.token_hex(12); c.execute('INSERT INTO records VALUES(?,?,?)',(ident,kind,canonical(body)));return ident
def rows(c,kind):return [dict(id=r['id'],**json.loads(r['body'])) for r in c.execute('SELECT * FROM records WHERE kind=? ORDER BY rowid',(kind,))]
def audit(c,role,action,ident):
    last=c.execute('SELECT hash FROM audit ORDER BY seq DESC LIMIT 1').fetchone(); prev=last[0] if last else '0'*64; body=canonical({'role':role,'action':action,'id':ident,'time':time.time()}); c.execute('INSERT INTO audit(body,hash) VALUES(?,?)',(body,hashlib.sha256((prev+body).encode()).hexdigest()))
def key():
    k=os.environ.get('SYSTEMSIQ_ARTIFACT_KEY','');
    if len(k)<32:raise HTTPException(503,'Artifact key missing')
    return k.encode()
class Strict(BaseModel):model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
class Event(Strict):
    event_id:str=Field(min_length=1,max_length=100); asset:str=Field(min_length=1,max_length=100); timestamp:float=Field(gt=0); temperature:float; vibration:float=Field(ge=0); pressure:float=Field(ge=0)
class Batch(Strict):events:list[Event]=Field(min_length=1,max_length=1000)
class Train(Strict):seed:int=Field(default=42,ge=0,le=100000)
class Predict(Strict):features:tuple[float,float,float]
class Hazard(Strict):requirement:str=Field(min_length=1,max_length=500); hazard:str=Field(min_length=1,max_length=500); severity:Literal['low','medium','high','critical']; evidence:str=Field(min_length=1,max_length=1000)
class Review(Strict):status:Literal['accepted_for_review','needs_work']; rationale:str=Field(min_length=1,max_length=1000)
class Release(Strict):version:str=Field(min_length=1,max_length=100); pre_release_defects:int=Field(ge=0); escaped_defects:int=Field(ge=0); tests_passed:int=Field(ge=0); tests_total:int=Field(gt=0)
class Node(Strict):id:str=Field(min_length=1,max_length=100);lat:float=Field(ge=-90,le=90);lon:float=Field(ge=-180,le=180)
class Topology(Strict):nodes:list[Node]=Field(min_length=1,max_length=1000);edges:list[tuple[str,str]]=Field(max_length=5000)
@app.get('/')
def home():return FileResponse(ROOT/'dashboard.html')
@app.get('/health')
def health():return {'status':'ok'}
@app.get('/ready')
def ready():
    with db():pass
    return {'status':'ready'}
@app.post('/api/events')
def events(b:Batch,role=Depends(allow('admin','engineer'))):
    added=0
    with db() as c:
        for e in b.events:
            body=e.model_dump(); ident='event:'+e.event_id; old=c.execute('SELECT body FROM records WHERE id=?',(ident,)).fetchone()
            if old:
                if old[0]!=canonical(body):raise HTTPException(409,'Conflicting event ID')
            else:put(c,'event',body,ident); added+=1
        audit(c,role,'ingest',str(added))
    return {'added':added}
@app.post('/api/train')
def train(b:Train,role=Depends(allow('admin','engineer'))):
    k=key()
    if not lock.acquire(False):raise HTTPException(409,'Training already running')
    try:
        result=benchmark(b.seed); blob=pickle.dumps(result.pop('model')); sig=hmac.new(k,blob,hashlib.sha256).hexdigest(); result['gate_passed']=result['validation_r2']>=.8
        with db() as c:
            ident=put(c,'model',result);c.execute('INSERT INTO artifacts VALUES(?,?,?)',(ident,blob,sig));audit(c,role,'train',ident)
        return {'id':ident,**result}
    finally:lock.release()
@app.post('/api/models/{ident}/promote')
def promote(ident:str,role=Depends(allow('admin'))):
    with db() as c:
        m=next((m for m in rows(c,'model') if m['id']==ident),None)
        if not m:raise HTTPException(404,'Unknown model')
        if not m['gate_passed']:raise HTTPException(409,'Quality gate failed')
        put(c,'promotion',{'model_id':ident});audit(c,role,'promote',ident)
    return {'active':ident}
@app.post('/api/predict')
def predict(b:Predict,role=Depends(allow('admin','engineer'))):
    with db() as c:
        promotions=rows(c,'promotion')
        if not promotions:raise HTTPException(409,'No promoted model')
        ident=promotions[-1]['model_id']; m=next(m for m in rows(c,'model') if m['id']==ident); x=np.array(b.features)
        if np.any(x< m['train_min']) or np.any(x>m['train_max']):raise HTTPException(422,'Outside training domain')
        a=c.execute('SELECT blob,signature FROM artifacts WHERE id=?',(ident,)).fetchone()
        if not a or not hmac.compare_digest(a[1],hmac.new(key(),a[0],hashlib.sha256).hexdigest()):raise HTTPException(503,'Artifact integrity failure')
        start=time.perf_counter(); p=float(pickle.loads(a[0]).predict(x.reshape(1,-1))[0]); latency=(time.perf_counter()-start)*1000; q=m['interval_half_width'];put(c,'prediction',{'model_id':ident,'latency_ms':latency,'features':x.tolist()});audit(c,role,'predict',ident)
    return {'prediction':p,'lower':p-q,'upper':p+q,'model_id':ident,'synthetic_only':True}
@app.post('/api/hazards')
def hazard(b:Hazard,role=Depends(allow('admin','engineer'))):
    with db() as c:ident=put(c,'hazard',b.model_dump());audit(c,role,'hazard',ident)
    return {'id':ident}
@app.post('/api/hazards/{ident}/review')
def review(ident:str,b:Review,role=Depends(allow('reviewer'))):
    with db() as c:
        if not any(x['id']==ident for x in rows(c,'hazard')):raise HTTPException(404,'Unknown hazard')
        put(c,'review',{'hazard_id':ident,**b.model_dump()});audit(c,role,'review',ident)
    return {'status':b.status,'certification':False}
@app.post('/api/releases')
def release(b:Release,role=Depends(allow('admin','engineer'))):
    if b.tests_passed>b.tests_total:raise HTTPException(422,'Invalid test counts')
    d=b.model_dump(); total=b.pre_release_defects+b.escaped_defects;d.update(escape_rate=b.escaped_defects/total if total else None,pass_rate=b.tests_passed/b.tests_total)
    with db() as c:ident=put(c,'release',d);audit(c,role,'release',ident)
    return {'id':ident,**d}
@app.post('/api/topology')
def graph(b:Topology,role=Depends(auth)):
    if len({n.id for n in b.nodes})!=len(b.nodes):raise HTTPException(422,'Duplicate node')
    try:return topology([n.model_dump() for n in b.nodes],b.edges)
    except ValueError as e:raise HTTPException(422,str(e))
@app.get('/api/dashboard')
def dashboard(role=Depends(auth)):
    with db() as c:
        ms=rows(c,'model');p=rows(c,'promotion');pred=rows(c,'prediction');ev=rows(c,'event');active=p[-1]['model_id'] if p else None; current=next((m for m in ms if m['id']==active),None); lat=[x['latency_ms'] for x in pred]; temps=[x['temperature'] for x in ev]; drift=None
        if len(temps)>=20:
            mid=len(temps)//2; drift=float(np.mean(temps[mid:])-np.mean(temps[:mid]))
        return {'synthetic_models':True,'events':len(ev),'assets':len({x['asset'] for x in ev}),'models':ms,'active':active,'benchmark':current or (ms[-1] if ms else None),'predictions':len(pred),'p95_ms':float(np.percentile(lat,95)) if lat else None,'temperature_mean_shift':drift,'hazards':rows(c,'hazard'),'reviews':rows(c,'review'),'releases':rows(c,'release')}
@app.get('/api/audit/verify')
def verify(role=Depends(allow('admin'))):
    with db() as c:
        prev='0'*64; count=0
        for r in c.execute('SELECT * FROM audit ORDER BY seq'):
            if r['hash']!=hashlib.sha256((prev+r['body']).encode()).hexdigest():return {'valid':False,'count':count}
            prev=r['hash'];count+=1
        return {'valid':True,'count':count}
