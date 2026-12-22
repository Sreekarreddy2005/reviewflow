"""Run with uvicorn app:app --host 127.0.0.1 --port 8000."""
import base64
import hashlib
import hmac
import json
from contextlib import asynccontextmanager
import os
import secrets
import sqlite3
import threading
from time import time
from fastapi import FastAPI, HTTPException, Request, Response, Depends
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from models import Account, Login, Project, Submission, Decision, PasswordChange
from storage import BASE, init, transaction, event, notify, verify, add_user, password_hash
import worker


@asynccontextmanager
async def lifespan(app):
    init()
    stop=threading.Event()
    if os.getenv('WORKERS','1')!='0':
        for handler in (worker.work,worker.deliver):
            threading.Thread(target=worker.loop,args=(stop,handler),daemon=True).start()
    yield
    stop.set()


app=FastAPI(title='Reviewflow',lifespan=lifespan,docs_url=None,redoc_url=None)
app.mount('/web', StaticFiles(directory=BASE/'web'),name='web')
attempts={}
lock=threading.Lock()


@app.middleware('http')
async def protection(req:Request,call_next):
    if req.method not in ('GET','HEAD'):
        if req.headers.get('x-reviewflow')!='1' or req.headers.get('content-type','').split(';')[0]!='application/json':
            return JSONResponse({'detail':'Use the same-origin app.'},403)
        if req.headers.get('sec-fetch-site','same-origin') not in ('same-origin','none'):
            return JSONResponse({'detail':'Cross-origin request denied.'},403)
        size=req.headers.get('content-length','')
        if not size.isdigit() or len(size)>9 or int(size)>24000000:
            return JSONResponse({'detail':'Request exceeds 24 MB or lacks Content-Length.'},413)
    r=await call_next(req)
    r.headers['Cache-Control']='no-store'
    r.headers['X-Content-Type-Options']='nosniff'
    r.headers['Referrer-Policy']='no-referrer'
    r.headers['Content-Security-Policy']="default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    return r


@app.exception_handler(RequestValidationError)
async def bad_input(req,exc):
    e=exc.errors()[0]
    return JSONResponse({'detail':' / '.join(map(str,e['loc'][1:]))+' — '+e['msg']},422)


@app.get('/')
def index():
    return FileResponse(BASE/'web'/'index.html')


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def identity(request:Request):
    with transaction() as db:
        row=db.execute("""SELECT u.email,u.role,u.name FROM users u JOIN sessions s ON u.email=s.email
                       WHERE s.digest=? AND expires>unixepoch()""",(digest(request.cookies.get('rf','')),)).fetchone()
        if not row:
            raise HTTPException(401,'Sign in to continue.')
        return dict(row)


def reviewer(user=Depends(identity)):
    if user['role']!='reviewer':
        raise HTTPException(403,'Reviewer access required.')
    return user


def worker_auth(request:Request):
    token=os.getenv('WORKER_TOKEN','')
    given=request.headers.get('x-worker-token','')
    if not token or not given or not hmac.compare_digest(given,token):
        raise HTTPException(403,'Valid worker token required.')


@app.post('/api/login')
def login(req:Request,resp:Response,details:Login):
    ip=req.client.host if req.client else 'local'
    with lock:
        recent=[t for t in attempts.get(ip,[]) if t>time()-300]
        if len(recent)>=15:
            raise HTTPException(429,'Too many attempts. Wait five minutes.')
        attempts[ip]=recent+[time()]
    with transaction() as db:
        row=db.execute('SELECT password FROM users WHERE email=?',(details.email,)).fetchone()
        if not row or not verify(details.password,row['password']):
            raise HTTPException(401,'Incorrect email or password.')
        token=secrets.token_urlsafe(40)
        db.execute('DELETE FROM sessions WHERE expires<=unixepoch()')
        db.execute('INSERT INTO sessions VALUES(?,?,unixepoch()+28800)',(digest(token),details.email))
    with lock:
        attempts.pop(ip,None)
    resp.set_cookie('rf',token,httponly=True,secure=os.getenv('SECURE_COOKIE')=='1',samesite='strict',max_age=28800)
    return {'ok':True}


@app.post('/api/logout')
def logout(req:Request,resp:Response):
    with transaction() as db:
        db.execute('DELETE FROM sessions WHERE digest=?',(digest(req.cookies.get('rf','')),))
    resp.delete_cookie('rf')
    return {'ok':True}


@app.post('/api/password')
def change_password(payload:PasswordChange, user=Depends(identity)):
    with transaction() as db:
        old=db.execute('SELECT password FROM users WHERE email=?',(user['email'],)).fetchone()[0]
        if not verify(payload.current,old):
            raise HTTPException(400,'Incorrect current password.')
        db.execute('UPDATE users SET password=? WHERE email=?',(password_hash(payload.new),user['email']))
        db.execute('DELETE FROM sessions WHERE email=?',(user['email'],))
    return {'ok':True}


@app.post('/api/users')
def create_user(payload:Account,user=Depends(reviewer)):
    with transaction() as db:
        try:
            add_user(db,payload,payload.role)
        except sqlite3.IntegrityError:
            raise HTTPException(409,'Email already in use.')
    return {'ok':True}


@app.post('/api/projects')
def create_project(payload:Project,user=Depends(identity)):
    if user['role']!='reviewer':
        payload=payload.model_copy(update={'owner':user['email'],'auto':False,'ai':True})
    elif not payload.owner:
        raise HTTPException(400,'Select a team member.')
    with transaction() as db:
        if user['role']=='reviewer' and not db.execute("SELECT 1 FROM users WHERE role='submitter' AND email=?",(payload.owner,)).fetchone():
            raise HTTPException(400,'Select a team member.')
        pid=db.execute('INSERT INTO projects(owner,policy) VALUES(?,?)',(payload.owner,payload.model_dump_json())).lastrowid
    return {'id':pid}


def project(db,pid,user):
    p=db.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone()
    if not p or (user['role']!='reviewer' and p['owner']!=user['email']):
        raise HTTPException(404,'Project not found.')
    return json.loads(p['policy'])


def latest(db,pid):
    return db.execute('SELECT id,version,status,created FROM submissions WHERE project=? ORDER BY version DESC LIMIT 1',(pid,)).fetchone()


def policy_view(p,user):
    if user['role']!='reviewer':
        p={**p,'checks':[{'requirement':c['requirement']} for c in p['checks']]}
    return p


@app.get('/api/workspace')
def workspace(user=Depends(identity)):
    admin=user['role']=='reviewer'
    with transaction() as db:
        rows=db.execute("""SELECT p.*,u.name owner_name,s.id sid,s.created,s.status,s.version,
                        json_extract(s.report,'$.score') score FROM projects p JOIN users u ON u.email=p.owner
                        LEFT JOIN submissions s ON s.id=(SELECT id FROM submissions WHERE project=p.id ORDER BY version DESC LIMIT 1)
                        WHERE p.owner=? OR ? ORDER BY coalesce(s.created,0) DESC,p.id DESC""",(user['email'],int(admin)))
        projects=[{'id':r['id'],'ownerName':r['owner_name'],'latest':r['sid'],'created':r['created'],
                   'version':r['version'] or 0,'status':r['status'] or 'Awaiting submission','score':r['score'],
                   **policy_view(json.loads(r['policy']),user)} for r in rows]
        members=[dict(r) for r in db.execute("SELECT name,email FROM users WHERE role='submitter'")] if admin else []
        reviewers=[dict(r) for r in db.execute("SELECT name,email FROM users WHERE role='reviewer'")] if admin else []
        settings={'AI configured':bool(os.getenv('OPENAI_API_KEY') or os.getenv('OPENAI_BASE_URL')),'Docker enabled':os.getenv('RUN_DOCKER')=='1',
                  'GitHub token':bool(os.getenv('GITHUB_TOKEN')),'Email enabled':os.getenv('SEND_EMAIL')=='1'} if admin else {}
    return {'demo':os.getenv('DEMO_ONLY')=='1','user':user,'projects':projects,'members':members,'reviewers':reviewers,'settings':settings}


@app.post('/api/projects/{pid}/submit')
def submit(pid:int,payload:Submission,user=Depends(identity)):
    with transaction() as db:
        p=project(db,pid,user)
        if user['email']!=p['owner']:
            raise HTTPException(403,'Only the assigned submitter can submit.')
        prev=latest(db,pid)
        if payload.previous!=(prev['version'] if prev else 0) or (prev and prev['status'] in ('Queued','Reviewing')):
            raise HTTPException(409,'Review in progress or stale version. Refresh before submitting.')
        v=payload.previous+1
        sid=db.execute("INSERT INTO submissions(project,version,created,payload,status) VALUES(?,?,unixepoch(),?,'Queued')",
                       (pid,v,payload.model_dump_json())).lastrowid
        event(db,sid,user['email'],f'Submitted v{v}')
        for r in db.execute("SELECT email FROM users WHERE role='reviewer'"):
            notify(db,sid,r['email'],f"{p['name']} v{v} · Submitted",
                   f"{user['name']} submitted {p['name']} for review.\n{p['repo']}\n\n{payload.overview}\n\nOpen Reviewflow for the assessment.")
    return {'id':sid}


@app.get('/api/projects/{pid}')
def read_project(pid:int,version:int=0,user=Depends(identity)):
    with transaction() as db:
        p=project(db,pid,user)
        versions=[dict(r) for r in db.execute('SELECT id,version,status,created FROM submissions WHERE project=? ORDER BY version DESC',(pid,))]
        row=db.execute('SELECT * FROM submissions WHERE project=? AND (?=0 OR version=?) ORDER BY version DESC LIMIT 1',(pid,version,version)).fetchone()
        if version and not row:
            raise HTTPException(404,'Version not found.')
        events=[dict(r) for r in db.execute("""SELECT e.*,s.version FROM events e JOIN submissions s ON e.submission=s.id
                           WHERE s.project=? ORDER BY e.id DESC""",(pid,))]
        if not row:
            return {'versions':[],'events':[]}
        sub=json.loads(row['payload'])
        sub['hasZip']=bool(sub.pop('archive',''))
        sub['hasPdf']=bool(sub.pop('problem_pdf',''))
        report=json.loads(row['report']) if row['report'] else None
        mail=[dict(r) for r in db.execute('SELECT * FROM mail WHERE submission=? ORDER BY id DESC',(row['id'],))] if user['role']=='reviewer' else []
        return {'submission':sub,'id':row['id'],'status':row['status'],'created':row['created'],'version':row['version'],
                'versions':versions,'events':events,'report':report,'mail':mail}


@app.get('/api/submissions/{sid}/pdf')
def download_pdf(sid:int,user=Depends(identity)):
    with transaction() as db:
        row=db.execute('SELECT project,payload FROM submissions WHERE id=?',(sid,)).fetchone()
        if not row:
            raise HTTPException(404,'Submission not found.')
        project(db,row['project'],user)
        sub=json.loads(row['payload'])
        encoded=sub.get('problem_pdf','')
        if not encoded:
            raise HTTPException(404,'No problem statement PDF attached.')
        name=''.join(c for c in (sub.get('problem_pdf_name') or 'problem-statement.pdf') if c.isalnum() or c in '._- ') or 'problem-statement.pdf'
        if not name.lower().endswith('.pdf'):
            name+='.pdf'
        return Response(content=base64.b64decode(encoded),media_type='application/pdf',
                        headers={'Content-Disposition':f'inline; filename="{name}"'})


def current_submission(db,sid):
    row=db.execute('SELECT * FROM submissions WHERE id=?',(sid,)).fetchone()
    if not row:
        raise HTTPException(404,'Submission not found.')
    if latest(db,row['project'])['id']!=sid or row['status'] in ('Queued','Reviewing'):
        raise HTTPException(409,'Only the latest completed review can be changed.')
    return row


@app.post('/api/reviews/{sid}/decision')
def decide(sid:int,d:Decision,user=Depends(reviewer)):
    with transaction() as db:
        row=current_submission(db,sid)
        if row['status'] in ('Approved','Rejected'):
            raise HTTPException(409,'Final decision recorded. Submit a new version.')
        if d.status=='Approved' and not d.acknowledged:
            raise HTTPException(400,'Confirm manual verification to override the automated assessment.')
        p=project(db,row['project'],user)
        db.execute('UPDATE submissions SET status=? WHERE id=?',(d.status,sid))
        event(db,sid,user['email'],d.status,d.note)
        subject=f"{p['name']} v{row['version']} · {d.status}"
        notify(db,sid,p['owner'],subject,subject+'\n\n'+d.note+'\n\nBest regards,\n'+user['name'])
    return {'ok':True}


@app.post('/api/reviews/{sid}/retry')
def retry(sid:int,user=Depends(reviewer)):
    with transaction() as db:
        row=current_submission(db,sid)
        if row['status']!='Manual review':
            raise HTTPException(409,'Retry is only available for manual reviews.')
        sub=json.loads(row['payload'])
        report=json.loads(row['report'])
        if report.get('revision') and not sub['archive']:
            sub['ref']=report['revision']
        db.execute("UPDATE submissions SET payload=?,status='Queued',report=NULL,attempts=0,lease=NULL WHERE id=?",
                   (json.dumps(sub),sid))
        event(db,sid,user['email'],'Requeued','Retry requested by reviewer.')
    return {'ok':True}


@app.post('/api/worker/lease')
def worker_lease(_=Depends(worker_auth)):
    with transaction() as db:
        row=db.execute("""SELECT s.*,p.policy,p.owner FROM submissions s JOIN projects p ON s.project=p.id
                      WHERE s.status='Queued' OR (s.status='Reviewing' AND s.lease<unixepoch())
                      ORDER BY s.id LIMIT 1""").fetchone()
        if not row:
            return {'job':None}
        sid=row['id']
        db.execute("UPDATE submissions SET status='Reviewing',lease=unixepoch()+1200,attempts=attempts+1 WHERE id=?",(sid,))
    return {'job':{'id':sid,'version':row['version'],'attempts':row['attempts'],'owner':row['owner'],
                   'policy':json.loads(row['policy']),'payload':json.loads(row['payload'])}}


@app.post('/api/worker/{sid}/complete')
async def worker_complete(sid:int,request:Request,_=Depends(worker_auth)):
    body=await request.json()
    report=body['report']
    text=body['text']
    attempts=int(body['attempts'])
    with transaction() as db:
        row=db.execute('SELECT s.version,p.policy,p.owner FROM submissions s JOIN projects p ON s.project=p.id WHERE s.id=?',(sid,)).fetchone()
        if not row:
            raise HTTPException(404,'Submission not found.')
        changed=db.execute("""UPDATE submissions SET status=?,report=?,lease=NULL
                            WHERE id=? AND status='Reviewing' AND attempts=?""",
                           (report['status'],json.dumps(report),sid,attempts+1))
        if not changed.rowcount:
            return {'ok':False}
        policy=json.loads(row['policy'])
        event(db,sid,'Review agent',report['status'],text)
        score=report['score'] if report['score'] is not None else 'Incomplete'
        subject=f"{policy['name']} v{row['version']} · {report['status']}"
        notify(db,sid,row['owner'],subject,f"{subject}\nScore: {score}\n\n{text}\n\nReviewflow")
        if report['status']=='Manual review':
            for r in db.execute("SELECT email FROM users WHERE role='reviewer'"):
                notify(db,sid,r['email'],subject,text)
    return {'ok':True}
