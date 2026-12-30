"""RevenueGuard release entry point. Synthetic sandbox, not a live clearinghouse."""
from accounts import app, account, role, write_role, admin
from upgrade import log
from app import db, risk, BASE
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from typing import Literal
from datetime import date
import sqlite3, csv, io
from fastapi.responses import StreamingResponse

def migrate():
    with db() as c:
        for table, name, definition in [
            ('services','patient_id','TEXT REFERENCES patients(id)'),
            ('services','procedure_code',"TEXT NOT NULL DEFAULT ''"),
            ('services','service_date',"TEXT NOT NULL DEFAULT ''"),
            ('claims','attempts','INTEGER NOT NULL DEFAULT 0'),
        ]:
            if name not in {r['name'] for r in c.execute(f'PRAGMA table_info({table})')}:
                c.execute(f'ALTER TABLE {table} ADD COLUMN {name} {definition}')
        c.executescript("""
        CREATE TABLE IF NOT EXISTS payer_events(
          id INTEGER PRIMARY KEY, claim_id INTEGER NOT NULL REFERENCES claims(id),
          attempt INTEGER NOT NULL, result TEXT NOT NULL, detail TEXT NOT NULL,
          created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(claim_id,attempt,result));
        CREATE INDEX IF NOT EXISTS idx_claim_status ON claims(status,created);
        CREATE INDEX IF NOT EXISTS idx_claim_payer ON claims(payer);
        CREATE INDEX IF NOT EXISTS idx_service_patient ON services(patient_id);
        CREATE INDEX IF NOT EXISTS idx_audit_created ON audit(created);
        CREATE INDEX IF NOT EXISTS idx_sessions_expiry ON sessions(expires);
        CREATE TRIGGER IF NOT EXISTS claim_service_guard BEFORE INSERT ON claims
          WHEN NOT EXISTS (SELECT 1 FROM services s JOIN patients p ON p.id=s.patient_id
            WHERE s.id=NEW.service_id AND s.amount=NEW.billed AND p.payer=NEW.payer)
          BEGIN SELECT RAISE(ABORT,'Invalid linked service, payer or amount'); END;
        CREATE TRIGGER IF NOT EXISTS claim_balance_guard BEFORE UPDATE OF paid ON claims
          WHEN NEW.paid<0 OR NEW.paid>NEW.billed
          BEGIN SELECT RAISE(ABORT,'Invalid claim balance'); END;
        """)
migrate()

# Keep the legacy route modules for audit/history, but use one authoritative
# release endpoint for each revised operation.
def remove(path, method):
    for route in list(app.routes):
        if getattr(route,'path',None)==path and method in getattr(route,'methods',set()):
            app.routes.remove(route)
for p,m in [('/api/services','POST'),('/api/services','GET'),('/api/claims','POST'),
            ('/api/claims','GET'),('/api/claims/{id}/submit','POST'),('/api/audit','GET'),
            ('/api/export','GET')]:
    remove(p,m)

class ServiceCreate(BaseModel):
    id: str = Field(min_length=1,max_length=80)
    patient_id: str = Field(min_length=1,max_length=80)
    amount: int = Field(gt=0,le=100000000)
    procedure_code: str = Field(min_length=3,max_length=12,pattern=r'^[A-Z0-9.]+$')
    service_date: date

class ClaimCreate(BaseModel):
    service_id: str = Field(min_length=1,max_length=80)
    eligibility: bool
    authorization: bool
    coding: bool

@app.post('/api/services',status_code=201)
def create_service(v:ServiceCreate,u=Depends(write_role)):
    if v.service_date>date.today(): raise HTTPException(422,'Service date cannot be in the future')
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        if not c.execute('SELECT 1 FROM patients WHERE id=?',(v.patient_id,)).fetchone():
            raise HTTPException(404,'Patient not found')
        try:
            c.execute('INSERT INTO services(id,amount,patient_id,procedure_code,service_date) VALUES(?,?,?,?,?)',
                      (v.id,v.amount,v.patient_id,v.procedure_code,str(v.service_date)))
        except sqlite3.IntegrityError: raise HTTPException(409,'Service ID already exists')
        log(c,u,'service_created')
    return {'id':v.id}

@app.get('/api/services')
def services(u=Depends(role)):
    with db() as c:
        return [dict(r) for r in c.execute('''SELECT s.*,p.payer,
            CASE WHEN EXISTS(SELECT 1 FROM claims WHERE service_id=s.id) THEN 'billed' ELSE 'unbilled' END billing_status
            FROM services s LEFT JOIN patients p ON p.id=s.patient_id ORDER BY s.id DESC LIMIT 500''')]

@app.post('/api/claims',status_code=201)
def create_claim(v:ClaimCreate,u=Depends(write_role)):
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        s=c.execute('SELECT s.amount,p.payer FROM services s JOIN patients p ON p.id=s.patient_id WHERE s.id=?',(v.service_id,)).fetchone()
        if not s: raise HTTPException(404,'Linked service not found')
        try:
            cur=c.execute('INSERT INTO claims(service_id,payer,billed,eligibility,authorization,coding) VALUES(?,?,?,?,?,?)',
                (v.service_id,s['payer'],s['amount'],v.eligibility,v.authorization,v.coding))
        except sqlite3.IntegrityError: raise HTTPException(409,'Service already billed')
        log(c,u,'create',cur.lastrowid)
        return {'id':cur.lastrowid,'billed':s['amount'],'payer':s['payer']}

@app.get('/api/claims')
def claims(u=Depends(role)):
    with db() as c:
        return [dict(r)|{'risk':risk(r)} for r in c.execute('''SELECT c.*,s.patient_id,s.procedure_code
            FROM claims c LEFT JOIN services s ON s.id=c.service_id ORDER BY c.id DESC LIMIT 500''')]

@app.post('/api/claims/{id}/submit')
def submit(id:int,u=Depends(write_role)):
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        r=c.execute('SELECT * FROM claims WHERE id=?',(id,)).fetchone()
        if not r: raise HTTPException(404,'Claim not found')
        if r['status']!='draft' or not all(r[k] for k in ('eligibility','authorization','coding')):
            raise HTTPException(409,'Claim must be draft and pass all local checks')
        attempt=r['attempts']+1
        c.execute("UPDATE claims SET status='submitted',attempts=? WHERE id=?",(attempt,id))
        c.execute('INSERT INTO payer_events(claim_id,attempt,result,detail) VALUES(?,?,?,?)',
                  (id,attempt,'submitted','Simulated outbound submission; no external transmission'))
        log(c,u,'mock_submit',id)
        return {'status':'submitted','attempt':attempt,'simulated':True}

class PayerResponse(BaseModel):
    decision: Literal['accepted','denied']
    reason: str = Field(default='',max_length=200)

@app.post('/api/claims/{id}/simulate')
def simulate(id:int,v:PayerResponse,u=Depends(write_role)):
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        r=c.execute('SELECT * FROM claims WHERE id=?',(id,)).fetchone()
        if not r or r['status']!='submitted': raise HTTPException(409,'Requires submitted claim')
        if c.execute("SELECT 1 FROM payer_events WHERE claim_id=? AND attempt=? AND result IN ('accepted','denied')",(id,r['attempts'])).fetchone():
            raise HTTPException(409,'Payer response already recorded for this attempt')
        reason=v.reason.strip()
        if v.decision=='denied' and not reason: raise HTTPException(422,'Denial reason required')
        c.execute('INSERT INTO payer_events(claim_id,attempt,result,detail) VALUES(?,?,?,?)',
                  (id,r['attempts'],v.decision,reason or 'Simulated acknowledgement'))
        if v.decision=='denied':
            c.execute('INSERT INTO denials VALUES(?,?,0) ON CONFLICT(claim_id) DO UPDATE SET reason=excluded.reason,resolved=0',(id,reason))
            c.execute("UPDATE claims SET status='denied' WHERE id=?",(id,))
        log(c,u,'mock_payer_'+v.decision,id)
        return {'simulated':True,'decision':v.decision}

@app.get('/api/payer_events')
def payer_events(u=Depends(role)):
    with db() as c: return [dict(r) for r in c.execute('SELECT * FROM payer_events ORDER BY id DESC LIMIT 500')]

@app.get('/api/audit')
def audit(a=Depends(admin)):
    with db() as c: return [dict(r) for r in c.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 500')]

@app.get('/api/overview')
def overview(u=Depends(role)):
    with db() as c:
        totals=dict(c.execute("""SELECT count(*) claims,coalesce(sum(billed),0) billed,
          coalesce(sum(paid),0) collected,coalesce(sum(CASE WHEN status IN ('submitted','partial','denied') THEN billed-paid ELSE 0 END),0) outstanding,
          coalesce(sum(CASE WHEN status='denied' THEN 1 ELSE 0 END),0) open_denials
          FROM claims""").fetchone())
        totals['unbilled']=c.execute('SELECT count(*) FROM services s WHERE NOT EXISTS(SELECT 1 FROM claims WHERE service_id=s.id)').fetchone()[0]
        totals['unbilled_amount']=c.execute('SELECT coalesce(sum(amount),0) FROM services s WHERE NOT EXISTS(SELECT 1 FROM claims WHERE service_id=s.id)').fetchone()[0]
        totals['collection_pct']=round(100*totals['collected']/totals['billed'],1) if totals['billed'] else 0
        totals['payer_totals']=[dict(r) for r in c.execute('SELECT payer,count(*) claims,sum(billed) billed,sum(paid) paid FROM claims GROUP BY payer ORDER BY billed DESC')]
        totals['risk_queue']=[dict(r)|{'risk':risk(r)} for r in c.execute("SELECT id,service_id,payer,billed,eligibility,authorization,coding FROM claims WHERE status='draft' ORDER BY id DESC LIMIT 500")]
        totals['risk_queue']=sorted(totals['risk_queue'],key=lambda r:r['risk'],reverse=True)[:10]
        totals['legacy_unlinked']=c.execute('SELECT count(*) FROM claims c LEFT JOIN services s ON s.id=c.service_id WHERE s.patient_id IS NULL').fetchone()[0]
        return totals

@app.get('/api/export')
def export(u=Depends(role)):
    with db() as c:
        rows=[dict(r) for r in c.execute('SELECT id,service_id,payer,billed,paid,eligibility,authorization,coding,status,created FROM claims ORDER BY id')]
        log(c,u,'export')
    out=io.StringIO()
    fields=['id','service_id','payer','billed','paid','eligibility','authorization','coding','status','created']
    w=csv.DictWriter(out,fieldnames=fields);w.writeheader()
    for r in rows:
        w.writerow({k:("'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v) for k,v in r.items()})
    return StreamingResponse(iter([out.getvalue()]),media_type='text/csv',headers={'Content-Disposition':'attachment; filename=claims.csv'})

remove('/api/claims/{id}/deny','POST')
class DenialRequest(BaseModel):
    reason: str = Field(min_length=1,max_length=200)
@app.post('/api/claims/{id}/deny')
def deny_compat(id:int,v:DenialRequest,u=Depends(write_role)):
    return simulate(id,PayerResponse(decision='denied',reason=v.reason),u)

@app.get('/api/claims/{id}/mock_eligibility')
def mock_eligibility(id:int,u=Depends(role)):
    """Echo local validation flags as a simulated check, not insurance verification."""
    with db() as c:
        r=c.execute('SELECT payer,eligibility,authorization,coding FROM claims WHERE id=?',(id,)).fetchone()
    if not r: raise HTTPException(404,'Claim not found')
    return {'simulated':True,'payer':r['payer'],'eligible':bool(r['eligibility']),
            'authorized':bool(r['authorization']),'local_code_check':bool(r['coding']),
            'message':'Local demo flags only; no payer or medical code lookup performed.'}

from upgrade import Remit, remit as legacy_remit
remove('/api/remittances','POST')
@app.post('/api/remittances')
def remittance(v:Remit,u=Depends(write_role)):
    with db() as c:
        r=c.execute('SELECT attempts FROM claims WHERE id=?',(v.claim_id,)).fetchone()
        if not r: raise HTTPException(404,'Claim not found')
        if r['attempts']>0 and not c.execute("SELECT 1 FROM payer_events WHERE claim_id=? AND attempt=? AND result='accepted'",(v.claim_id,r['attempts'])).fetchone():
            raise HTTPException(409,'Record simulated acceptance before reconciliation')
    return legacy_remit(v,u)
