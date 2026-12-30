from fastapi import FastAPI, HTTPException, Depends
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
import sqlite3, os, secrets, random
from pathlib import Path
from sklearn.linear_model import LogisticRegression
from contextlib import contextmanager
BASE=Path(__file__).parent
DB=os.getenv('RCM_DB',str(BASE/'rcm.db'))
app=FastAPI(title='RevenueGuard AI')
security=HTTPBasic()
def auth(c:HTTPBasicCredentials=Depends(security)):
    password=os.getenv('RCM_PASSWORD','')
    if not password or not secrets.compare_digest(c.username,'analyst') or not secrets.compare_digest(c.password,password):
        raise HTTPException(401,'Invalid credentials',headers={'WWW-Authenticate':'Basic'})
    return c.username
@contextmanager
def db():
    c=sqlite3.connect(DB, timeout=10); c.row_factory=sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON'); c.execute('PRAGMA busy_timeout=10000')
    try:
        with c: yield c
    finally: c.close()
def init():
    with db() as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.executescript("""CREATE TABLE IF NOT EXISTS claims(id INTEGER PRIMARY KEY, service_id TEXT UNIQUE NOT NULL, payer TEXT NOT NULL, billed INTEGER NOT NULL CHECK(billed>0), paid INTEGER NOT NULL DEFAULT 0, eligibility INTEGER NOT NULL, authorization INTEGER NOT NULL, coding INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'draft', created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP); CREATE TABLE IF NOT EXISTS services(id TEXT PRIMARY KEY, amount INTEGER NOT NULL); CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, action TEXT, claim_id INTEGER, actor TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);""")
init()
r=random.Random(42); X=[]; y=[]
for i in range(3000):
    f=[r.randrange(2) for _ in range(3)]; X.append(f); y.append(int(r.random()<min(.95,.04+.35*(1-f[0])+.30*(1-f[1])+.25*(1-f[2]))))
model=LogisticRegression().fit(X,y)
def risk(row): return round(float(model.predict_proba([[row['eligibility'],row['authorization'],row['coding']]])[0,1]),3)
class Claim(BaseModel):
    service_id:str=Field(min_length=1,max_length=80)
    payer:str=Field(min_length=1,max_length=80)
    billed:int=Field(gt=0,le=100000000)
    eligibility:bool
    authorization:bool
    coding:bool
@app.get('/')
def home(user=Depends(auth)): return FileResponse(BASE/'static/index.html')
@app.get('/api/claims')
def claims(user=Depends(auth)):
    with db() as c: return [dict(x)|{'risk':risk(x)} for x in c.execute('SELECT * FROM claims ORDER BY id DESC LIMIT 500')]
@app.post('/api/claims',status_code=201)
def create(v:Claim,user=Depends(auth)):
    with db() as c:
        try:
            cur=c.execute('INSERT INTO claims(service_id,payer,billed,eligibility,authorization,coding) VALUES(?,?,?,?,?,?)',(v.service_id,v.payer,v.billed,v.eligibility,v.authorization,v.coding)); c.execute('INSERT INTO audit(action,claim_id,actor) VALUES(?,?,?)',('create',cur.lastrowid,user)); return {'id':cur.lastrowid}
        except sqlite3.IntegrityError: raise HTTPException(409,'Service already billed')
@app.post('/api/claims/{id}/submit')
def submit(id:int,user=Depends(auth)):
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); row=c.execute('SELECT * FROM claims WHERE id=?',(id,)).fetchone()
        if not row: raise HTTPException(404,'Claim not found')
        if row['status']!='draft' or not all(row[k] for k in ['eligibility','authorization','coding']): raise HTTPException(409,'Claim fails validation or is not draft')
        c.execute("UPDATE claims SET status='submitted' WHERE id=?",(id,)); c.execute('INSERT INTO audit(action,claim_id,actor) VALUES(?,?,?)',('mock_submit',id,user)); return {'status':'submitted','simulated':True}
@app.get('/api/metrics')
def metrics(user=Depends(auth)):
    with db() as c:
        row=dict(c.execute("SELECT count(*) claims,coalesce(sum(billed),0) billed,coalesce(sum(paid),0) collected,coalesce(sum(CASE WHEN status IN ('submitted','partial','denied') THEN billed-paid ELSE 0 END),0) outstanding FROM claims").fetchone()); row['unbilled']=c.execute('SELECT count(*) FROM services s WHERE NOT EXISTS(SELECT 1 FROM claims c WHERE c.service_id=s.id)').fetchone()[0]; return row
@app.get('/api/audit')
def audit(user=Depends(auth)):
    with db() as c:return [dict(x) for x in c.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 100')]
