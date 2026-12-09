from upgrade import app, identity, writer, db, log
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, Field
from datetime import date
import sqlite3

@app.middleware('http')
async def protections(request: Request, call_next):
    if request.method not in ('GET','HEAD','OPTIONS') and request.headers.get('sec-fetch-site') == 'cross-site':
        from fastapi.responses import JSONResponse
        return JSONResponse({'detail':'Cross-site write blocked'},403)
    response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['X-Frame-Options']='DENY'
    response.headers['Cache-Control']='no-store'
    response.headers['Referrer-Policy']='no-referrer'
    return response

@app.get('/health')
def health():
    with db() as c: c.execute('SELECT 1').fetchone()
    return {'status':'ok'}

@app.get('/api/services')
def services(u=Depends(identity)):
    with db() as c:return [dict(r) for r in c.execute('SELECT * FROM services ORDER BY id LIMIT 500')]

@app.get('/api/remittances')
def remittances(u=Depends(identity)):
    with db() as c:return [dict(r) for r in c.execute('SELECT * FROM remittances ORDER BY created DESC LIMIT 500')]

@app.get('/api/denials')
def denials(u=Depends(identity)):
    with db() as c:return [dict(r) for r in c.execute('SELECT * FROM denials')]

@app.get('/api/ar')
def ar(as_of:date=None,u=Depends(identity)):
    day=(as_of or date.today()).isoformat()
    with db() as c:
        rows=[dict(r) for r in c.execute("SELECT id,payer,billed-paid balance,CAST(julianday(?) - julianday(date(created)) AS INTEGER) age_days FROM claims WHERE status IN ('submitted','partial','denied') AND date(created)<=?",(day,day))]
    buckets={k:0 for k in ('0-30','31-60','61-90','91+')}
    for r in rows:
        a=r['age_days']; r['bucket']='0-30' if a<=30 else '31-60' if a<=60 else '61-90' if a<=90 else '91+'; buckets[r['bucket']]+=r['balance']
    return {'as_of':day,'basis':'claim creation date; current balances, not historical snapshot','buckets':buckets,'claims':rows}
# Legacy direct payment bypasses remittance ledger; disable it in this release.
for route in list(app.routes):
    if getattr(route,'path','')=='/api/claims/{id}/payment': app.routes.remove(route)
