"""Local database accounts and revocable cookie sessions."""
import hashlib, hmac, os, secrets, time
from collections import deque
from threading import Lock
from fastapi import Request, Depends, HTTPException
from fastapi.responses import RedirectResponse, FileResponse, JSONResponse
from pydantic import BaseModel, Field
from enterprise import app, db, identity, writer, log
from app import auth, BASE
from typing import Literal

def digest(p,s): return hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(s),600000).hex()
def token_hash(t): return hashlib.sha256(t.encode()).hexdigest()
with db() as c:
    c.executescript("""CREATE TABLE IF NOT EXISTS accounts(username TEXT PRIMARY KEY,role TEXT NOT NULL CHECK(role IN ('admin','billing','analyst')),salt TEXT NOT NULL,password_hash TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 1); CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,username TEXT NOT NULL,expires INTEGER NOT NULL);""")
    for role in ('admin','billing','analyst'):
        p=os.getenv('RCM_'+role.upper()+'_PASSWORD')
        if p:
            if len(p)<12: raise RuntimeError('Initial account passwords must be at least 12 characters')
            s=secrets.token_hex(16)
            c.execute('INSERT OR IGNORE INTO accounts VALUES(?,?,?,?,1)',(role,role,s,digest(p,s)))
def account(request:Request):
    t=request.cookies.get('rcm_session','')
    if not t: raise HTTPException(401,'Sign in required')
    with db() as c:
        r=c.execute('SELECT a.username,a.role FROM sessions s JOIN accounts a ON a.username=s.username WHERE s.token_hash=? AND s.expires>? AND a.active=1',(token_hash(t),int(time.time()))).fetchone()
    if not r: raise HTTPException(401,'Session expired')
    return dict(r)
def role(a=Depends(account)): return a['role']
def write_role(a=Depends(account)):
    if a['role'] not in ('admin','billing'): raise HTTPException(403,'Read-only role')
    return a['username']
def admin(a=Depends(account)):
    if a['role']!='admin': raise HTTPException(403,'Admin required')
    return a
app.dependency_overrides[auth]=role
app.dependency_overrides[identity]=role
app.dependency_overrides[writer]=write_role
# Existing write routes are guarded independently of their original dependency graph.
@app.middleware('http')
async def session_guard(request:Request,call_next):
    path=request.url.path
    if request.method not in ('GET','HEAD','OPTIONS'):
        origin=request.headers.get('origin')
        if origin and origin.rstrip('/')!=str(request.base_url).rstrip('/'):
            return JSONResponse({'detail':'Origin mismatch'},403)
        if path.startswith('/api/') and path!='/api/login':
            try:
                a=account(request)
                if path!='/api/logout' and a['role']=='analyst': raise HTTPException(403,'Read-only role')
            except HTTPException as e:return JSONResponse({'detail':e.detail},e.status_code)
    return await call_next(request)
# Local single-process throttling; deploy behind a shared rate limiter for multiple workers.
_attempts = {}
_attempt_lock = Lock()
def throttle(request):
    ip = request.client.host if request.client else 'unknown'
    now = time.monotonic()
    with _attempt_lock:
        for key in list(_attempts):
            if not _attempts[key] or now - _attempts[key][-1] >= 60: del _attempts[key]
        if len(_attempts) >= 4096 and ip not in _attempts:
            raise HTTPException(429,'Try again later')
        bucket = _attempts.setdefault(ip,deque())
        while bucket and now-bucket[0]>=60: bucket.popleft()
        if len(bucket)>=8: raise HTTPException(429,'Too many sign-in attempts; retry in one minute')
        bucket.append(now)

class Login(BaseModel):
    username:str=Field(min_length=1,max_length=80)
    password:str=Field(min_length=1,max_length=256)
class NewAccount(Login):
    role:Literal['admin','billing','analyst']
@app.post('/api/login')
def login(v:Login,request:Request):
    throttle(request)
    with db() as c:
        r=c.execute('SELECT * FROM accounts WHERE username=? AND active=1',(v.username,)).fetchone()
        candidate=digest(v.password,r['salt'] if r else '00'*16)
        if not r or not hmac.compare_digest(candidate,r['password_hash']):raise HTTPException(401,'Invalid credentials')
        t=secrets.token_urlsafe(32)
        c.execute('DELETE FROM sessions WHERE expires<=? OR token_hash=?',(int(time.time()),token_hash(request.cookies.get('rcm_session',''))))
        c.execute('INSERT INTO sessions VALUES(?,?,?)',(token_hash(t),r['username'],int(time.time())+28800))
        log(c,r['username'],'login')
    response=JSONResponse({'role':r['role'],'portal':'/portal/'+r['role']})
    response.set_cookie('rcm_session',t,httponly=True,samesite='strict',secure=os.getenv('RCM_SECURE_COOKIE')=='1',max_age=28800)
    return response
@app.post('/api/logout')
def logout(request:Request,a=Depends(account)):
    with db() as c:
        c.execute('DELETE FROM sessions WHERE token_hash=?',(token_hash(request.cookies['rcm_session']),))
        log(c,a['username'],'logout')
    response=JSONResponse({'status':'signed_out'});response.delete_cookie('rcm_session');return response
@app.get('/api/users')
def users(a=Depends(admin)):
    with db() as c:return [dict(r) for r in c.execute('SELECT username,role,active FROM accounts ORDER BY username')]
@app.post('/api/users',status_code=201)
def create_user(v:NewAccount,a=Depends(admin)):
    if len(v.password)<12:raise HTTPException(422,'Use at least 12 characters')
    s=secrets.token_hex(16)
    with db() as c:
        if c.execute('SELECT 1 FROM accounts WHERE username=?',(v.username,)).fetchone():raise HTTPException(409,'Username exists')
        c.execute('INSERT INTO accounts VALUES(?,?,?,?,1)',(v.username,v.role,s,digest(v.password,s)));log(c,a['username'],'user_created')
    return {'username':v.username}
class AccountChange(BaseModel):
    role:Literal['admin','billing','analyst']
    active:bool
@app.post('/api/users/{username}')
def change_user(username:str,v:AccountChange,a=Depends(admin)):
    if username==a['username']:raise HTTPException(409,'Cannot modify own account')
    with db() as c:
        if not c.execute('UPDATE accounts SET role=?,active=? WHERE username=?',(v.role,int(v.active),username)).rowcount:raise HTTPException(404,'Account not found')
        c.execute('DELETE FROM sessions WHERE username=?',(username,));log(c,a['username'],'user_changed')
    return {'status':'updated'}
for route in list(app.routes):
    if getattr(route,'path','')=='/':app.routes.remove(route)
@app.get('/')
def root(request:Request):
    try:return RedirectResponse('/portal/'+account(request)['role'])
    except HTTPException:return FileResponse(BASE/'static/login.html')
@app.get('/portal/{portal}')
def portal(portal:str,request:Request):
    try:a=account(request)
    except HTTPException:return RedirectResponse('/')
    if portal!=a['role']:raise HTTPException(403,'Wrong portal')
    return FileResponse(BASE/'static/index.html')
