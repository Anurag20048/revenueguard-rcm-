from app import app, db, auth, risk, model, BASE, security
from fastapi import Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from fastapi.security import HTTPBasicCredentials
import csv, io, os, secrets, sqlite3
def identity(c:HTTPBasicCredentials=Depends(security)):
    for role in ('admin','billing','analyst'):
        pw=os.getenv('RCM_'+role.upper()+'_PASSWORD') or (os.getenv('RCM_PASSWORD') if role=='analyst' else None)
        if pw and secrets.compare_digest(c.username,role) and secrets.compare_digest(c.password,pw): return role
    raise HTTPException(401,'Invalid credentials',headers={'WWW-Authenticate':'Basic'})
app.dependency_overrides[auth]=identity
def writer(u=Depends(identity)):
    if u not in ('admin','billing'): raise HTTPException(403,'Read-only role')
    return u
from fastapi.dependencies.utils import get_dependant
for route in app.routes:
    if getattr(route,'methods',set()) & {'POST'}:
        for dep in route.dependant.dependencies:
            if dep.call is auth: dep.call=writer; dep.dependencies=get_dependant(path=route.path,call=writer).dependencies
with db() as c:
    c.executescript("""CREATE TABLE IF NOT EXISTS patients(id TEXT PRIMARY KEY, name TEXT NOT NULL, payer TEXT NOT NULL); CREATE TABLE IF NOT EXISTS remittances(ref TEXT PRIMARY KEY, claim_id INTEGER NOT NULL, cents INTEGER NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP); CREATE TABLE IF NOT EXISTS denials(claim_id INTEGER PRIMARY KEY, reason TEXT NOT NULL, resolved INTEGER DEFAULT 0);""")
class Patient(BaseModel):
    id:str=Field(min_length=1,max_length=80)
    name:str=Field(min_length=1,max_length=120)
    payer:str=Field(min_length=1,max_length=80)
class Service(BaseModel):
    id:str=Field(min_length=1,max_length=80)
    amount:int=Field(gt=0)
class Remit(BaseModel):
    ref:str=Field(min_length=1,max_length=100)
    claim_id:int
    cents:int=Field(gt=0)
class Denial(BaseModel):
    reason:str=Field(min_length=1,max_length=200)
class Correction(BaseModel):
    eligibility:bool
    authorization:bool
    coding:bool
def log(c,u,action,id=None): c.execute('INSERT INTO audit(action,claim_id,actor) VALUES(?,?,?)',(action,id,u))
@app.get('/api/me')
def me(u=Depends(identity)): return {'role':u}
@app.get('/api/patients')
def patients(u=Depends(identity)):
    with db() as c:return [dict(r) for r in c.execute('SELECT * FROM patients ORDER BY id LIMIT 500')]
@app.post('/api/patients')
def patient(v:Patient,u=Depends(writer)):
    with db() as c:
        try:c.execute('INSERT INTO patients VALUES(?,?,?)',(v.id,v.name,v.payer))
        except sqlite3.IntegrityError:raise HTTPException(409,'Patient ID already exists')
        log(c,u,'patient_created');return {'id':v.id}
@app.post('/api/services')
def service(v:Service,u=Depends(writer)):
    with db() as c:
        try:c.execute('INSERT INTO services VALUES(?,?)',(v.id,v.amount))
        except sqlite3.IntegrityError:raise HTTPException(409,'Service ID already exists')
        log(c,u,'service_created');return {'id':v.id}
@app.get('/api/leakage')
def leakage(u=Depends(identity)):
    with db() as c:return [dict(r) for r in c.execute('SELECT * FROM services WHERE id NOT IN (SELECT service_id FROM claims)')]
@app.post('/api/claims/{id}/deny')
def deny(id:int,v:Denial,u=Depends(writer)):
    with db() as c:
        c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT * FROM claims WHERE id=?',(id,)).fetchone()
        if not r or r['status']!='submitted':raise HTTPException(409,'Requires submitted claim')
        c.execute('INSERT INTO denials VALUES(?,?,0) ON CONFLICT(claim_id) DO UPDATE SET reason=excluded.reason,resolved=0',(id,v.reason));c.execute("UPDATE claims SET status='denied' WHERE id=?",(id,));log(c,u,'denied',id);return {'status':'denied'}
@app.post('/api/claims/{id}/correct')
def correct(id:int,v:Correction,u=Depends(writer)):
    with db() as c:
        c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT * FROM claims WHERE id=?',(id,)).fetchone()
        if not r or r['status'] not in ('draft','denied'):raise HTTPException(409,'Requires draft or denied claim')
        c.execute("UPDATE claims SET eligibility=?,authorization=?,coding=?,status='draft' WHERE id=?",(v.eligibility,v.authorization,v.coding,id));c.execute('UPDATE denials SET resolved=1 WHERE claim_id=?',(id,));log(c,u,'corrected',id);return {'status':'draft'}
@app.post('/api/remittances')
def remit(v:Remit,u=Depends(writer)):
    with db() as c:
        c.execute('BEGIN IMMEDIATE');old=c.execute('SELECT * FROM remittances WHERE ref=?',(v.ref,)).fetchone()
        if old:
            if old['claim_id']==v.claim_id and old['cents']==v.cents:return {'status':'duplicate_ignored'}
            raise HTTPException(409,'Conflicting reference')
        r=c.execute('SELECT * FROM claims WHERE id=?',(v.claim_id,)).fetchone()
        if not r or r['status'] not in ('submitted','partial') or r['paid']+v.cents>r['billed']:raise HTTPException(409,'Unmatched or excessive remittance')
        total=r['paid']+v.cents;status='paid' if total==r['billed'] else 'partial';c.execute('INSERT INTO remittances(ref,claim_id,cents) VALUES(?,?,?)',(v.ref,v.claim_id,v.cents));c.execute('UPDATE claims SET paid=?,status=? WHERE id=?',(total,status,v.claim_id));log(c,u,'reconciled',v.claim_id);return {'status':status}
@app.get('/api/analytics')
def analytics(u=Depends(identity)):
    with db() as c:
        return {'by_status':[dict(r) for r in c.execute('SELECT status,count(*) count,sum(billed) billed,sum(paid) paid FROM claims GROUP BY status')], 'aging':[dict(r) for r in c.execute("SELECT CASE WHEN julianday('now')-julianday(created)<31 THEN '0-30' WHEN julianday('now')-julianday(created)<61 THEN '31-60' WHEN julianday('now')-julianday(created)<91 THEN '61-90' ELSE '91+' END bucket,sum(billed-paid) outstanding FROM claims WHERE status IN ('submitted','partial','denied') GROUP BY bucket")], 'denials':[dict(r) for r in c.execute('SELECT reason,count(*) count FROM denials GROUP BY reason')]}
@app.get('/api/claims/{id}/explain')
def explain(id:int,u=Depends(identity)):
    with db() as c:r=c.execute('SELECT * FROM claims WHERE id=?',(id,)).fetchone()
    if not r:raise HTTPException(404,'Claim not found')
    return {'risk':risk(r),'log_odds_contributions':{k:float(model.coef_[0,i])*(int(r[k])-1) for i,k in enumerate(('eligibility','authorization','coding'))},'synthetic':True}
@app.get('/api/export')
def export(u=Depends(identity)):
    with db() as c:rows=[dict(r) for r in c.execute('SELECT * FROM claims')];log(c,u,'export')
    out=io.StringIO();w=csv.DictWriter(out,fieldnames=['id','service_id','payer','billed','paid','eligibility','authorization','coding','status','created']);w.writeheader()
    for r in rows:
        for k,v in r.items():
            if isinstance(v,str) and v.startswith(('=','+','-','@','\t','\r')):r[k]="'"+v
        w.writerow(r)
    return StreamingResponse(iter([out.getvalue()]),media_type='text/csv',headers={'Content-Disposition':'attachment; filename=claims.csv'})
