import base64
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
import httpx
from fastapi.testclient import TestClient
from PIL import Image

import storage
import source
import review
import runner
import worker
from app import app
from models import Account, Project, Submission

ROOT=Path(__file__).resolve().parents[1]
PW='local-fixture-only!'
ADMIN='reviewer@example.com'
OWNER='team@example.com'
REPO='https://github.com/example/invoice'
POLICY={'owner':OWNER,'name':'Invoice IQ','repo':REPO,'runtime':'python','entry':'main.py',
        'checks':[{'requirement':'Add 18% tax','stdin':'10000','expected':'11800'}],
        'ai':True,'auto':True,'threshold':90}


def picture():
    buf=io.BytesIO()
    Image.new('RGB',(16,16),'navy').save(buf,format='PNG')
    return 'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()


def bundle(root=''):
    buf=io.BytesIO()
    with ZipFile(buf,'w') as z:
        for name in ['main.py','README.md','tests/test_invoice.py']:
            z.writestr(root+name,(ROOT/'example'/name).read_bytes())
    return buf.getvalue()


def payload():
    return {'overview':'Invoice tax','problem':'Manual tax entry','expected':'18% tax',
            'current':'Tax added','tests':[{'title':'Tax','want':'11800','got':'11800','result':'Pass'}],
            'shots':[picture()],'previous':0,'block':'','ref':'HEAD','evidence':'Tax log','link':'','archive':''}


def model_result():
    return {'criteria':[{'criterion':1,'source':'main.py','verdict':'supported','reason':'Gross computed'}],
            'evidence':'supports','summary':'Implemented','visual_notes':'Example verified','findings':[]}


def response(output):
    return httpx.Response(200,request=httpx.Request('POST','https://api.openai.com/v1/responses'),
                          json={'status':'completed','output':[{'content':[{'type':'output_text','text':json.dumps(output)}]}]})


class Flow(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(storage,'DB',Path(tmp.name)/'app.db'))
        self.enterContext(patch.dict(os.environ,{'RUN_DOCKER':'0','SEND_EMAIL':'0','SECURE_COOKIE':'0',
                                                'OPENAI_API_KEY':'','OPENAI_BASE_URL':'','WORKERS':'0','GITHUB_TOKEN':''}))
        self.client=self.enterContext(TestClient(app))
        self.client.headers.update({'x-reviewflow':'1'})
        with storage.transaction() as db:
            storage.add_user(db,Account(name='Reviewer',email=ADMIN,password=PW),'reviewer')
        self.login(ADMIN)

    def login(self,email):
        r=self.client.post('/api/login',json={'email':email,'password':PW})
        self.assertEqual(r.status_code,200,r.text)

    def post(self,path,obj,code=200):
        r=self.client.post('/api/'+path,json=obj)
        self.assertEqual(r.status_code,code,r.text[:300])
        return r.json()

    def assign(self):
        self.post('users',{'name':'Team','email':OWNER,'password':PW})
        self.post('projects',POLICY)
        self.login(OWNER)

    def test_revision_permissions_and_decision(self):
        self.assertIn('/web/app.js',self.client.get('/').text)
        self.assertEqual(self.client.get('/web/app.js').status_code,200)
        self.assertEqual(self.client.get('/.env').status_code,404)
        self.post('users',{'name':'Other','email':'other@example.com','password':PW})
        self.assign()
        self.post('users',{'name':'Blocked','email':'x@example.com','password':PW},403)
        own=self.post('projects',dict(POLICY,name='Self Project',owner='other@example.com',auto=True))
        ws_projects=self.client.get('/api/workspace').json()['projects']
        created_self=[x for x in ws_projects if x['id']==own['id']][0]
        self.assertEqual(created_self['owner'],OWNER)
        self.assertFalse(created_self['auto'])
        self.assertNotIn('stdin',ws_projects[0]['checks'][0])
        sub=payload()
        sub['archive']=base64.b64encode(bundle()).decode()
        sub['tests'][0]['result']='Fail'
        self.post('projects/1/submit',sub)
        self.post('projects/1/submit',sub,409)
        self.assertTrue(worker.work())
        info=self.client.get('/api/projects/1').json()
        self.assertEqual(info['status'],'Revision required')
        self.assertIsNone(info['report']['score'])
        self.assertTrue(info['report']['metrics']['instructions'])
        self.assertFalse(info['mail'])
        self.post('reviews/1/decision',{'status':'Approved','note':'ok'},403)
        self.login('other@example.com')
        self.assertEqual(self.client.get('/api/projects/1').status_code,404)
        self.post('projects/1/submit',sub,404)
        self.login(OWNER)
        sub['previous']=1
        sub['tests'][0]['result']='Pass'
        self.post('projects/1/submit',sub)
        worker.work()
        self.login(ADMIN)
        info=self.client.get('/api/projects/1').json()
        self.assertEqual(info['status'],'Manual review')
        self.assertEqual(len(info['versions']),2)
        self.assertTrue(all(m['state']=='draft' for m in info['mail']))
        self.post('reviews/1/decision',{'status':'Approved','note':'ok'},409)
        self.post('reviews/2/decision',{'status':'Approved','note':'ok'},400)
        self.post('reviews/2/decision',{'status':'Approved','note':'Independent check complete','acknowledged':True})
        self.assertEqual(self.client.get('/api/projects/1').json()['status'],'Approved')
        self.assertEqual(self.client.get('/api/projects/1?version=1').json()['status'],'Revision required')
        self.post('reviews/2/decision',{'status':'Rejected','note':'overwrite'},409)
        self.post('logout',{})
        self.assertEqual(self.client.get('/api/workspace').status_code,401)

    def test_auto_approval_and_negative_case(self):
        self.assign()
        os.environ.update(RUN_DOCKER='1',OPENAI_API_KEY='dummy')
        self.post('projects/1/submit',payload())
        with patch('source.github',return_value=(bundle('repo-123/'),'a'*40)), \
             patch('runner.invoke',return_value=('ok','11800')) as proc, \
             patch('review.httpx.post',return_value=response(model_result())) as ai:
            worker.work()
            r=self.client.get('/api/projects/1').json()['report']
            self.assertEqual(r['score'],100,r)
            self.assertEqual(r['status'],'Approved')
            self.assertEqual(proc.call_args.args[-1],'10000')
            self.assertIn('input_image',str(ai.call_args.kwargs['json']))
            sub=payload()
            sub['previous']=1
            self.post('projects/1/submit',sub)
            proc.return_value=('ok','9000')
            worker.work()
            r=self.client.get('/api/projects/1').json()['report']
            self.assertEqual(r['status'],'Revision required')
            self.assertEqual(r['runs'][0]['actual'],'9000')
            self.assertLess(r['score'],90)

    def test_reject_unsafe_requests(self):
        self.assertEqual(self.client.post('/api/logout',json={},headers={'x-reviewflow':''}).status_code,403)
        self.post('projects',dict(POLICY,repo='https://untrusted.example/repo'),422)
        self.post('projects',dict(POLICY,entry='../file'),422)
        self.post('projects',dict(POLICY,ai=False),422)
        self.post('projects',dict(POLICY,threshold=50),422)
        self.post('projects',dict(POLICY,runtime='static'),422)
        self.post('projects/1/submit',dict(payload(),shots=['invalid']),422)

    def test_password_change(self):
        self.post('password',{'current':PW,'new':PW+'new'})
        self.assertEqual(self.client.get('/api/workspace').status_code,401)
        self.post('login',{'email':ADMIN,'password':PW},401)
        self.post('login',{'email':ADMIN,'password':PW+'new'})

    def test_email_delivery(self):
        self.assign()
        os.environ.update(SEND_EMAIL='1',SMTP_HOST='smtp.example.com',SMTP_FROM=ADMIN,SMTP_SSL='0',SMTP_USER='')
        self.post('projects/1/submit',payload())
        with patch('worker.smtplib.SMTP') as smtp:
            self.assertTrue(worker.deliver())
            instance=smtp.return_value
            instance.starttls.assert_called_once()
            msg=instance.send_message.call_args.args[0]
            self.assertEqual(msg['To'],ADMIN)
        with storage.transaction() as db:
            self.assertEqual(db.execute('SELECT state FROM mail').fetchone()[0],'sent')


class Engine(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ,{'RUN_DOCKER':'1','OPENAI_API_KEY':'dummy','OPENAI_BASE_URL':'','GITHUB_TOKEN':''}))
        self.enterContext(patch('source.github',return_value=(bundle('repo-123/'),'b'*40)))
        self.proc=self.enterContext(patch('runner.invoke',return_value=('ok','11800')))
        self.ai=self.enterContext(patch('review.httpx.post',return_value=response(model_result())))

    def test_no_ai_fails_closed(self):
        self.ai.side_effect=httpx.ReadTimeout('timeout')
        report=review.evaluate(POLICY,payload())
        self.assertEqual(report['status'],'Manual review')
        self.assertIsNone(report['score'])

    def test_unknown_citation(self):
        a=model_result()
        a['criteria'][0]['source']='invented.py'
        self.ai.return_value=response(a)
        self.assertEqual(review.evaluate(POLICY,payload())['status'],'Manual review')

    def test_missing_execution(self):
        self.proc.return_value=('unavailable','Docker unavailable')
        r=review.evaluate(POLICY,payload())
        self.assertEqual(r['status'],'Manual review')
        self.assertIsNone(r['score'])

    def test_critical_issue_blocks_high_score(self):
        a=model_result()
        a['findings']=[{'area':'performance','severity':'critical','source':'main.py','gap':'delay','correction':'remove delay'}]
        self.ai.return_value=response(a)
        r=review.evaluate(POLICY,payload())
        self.assertEqual(r['score'],95)
        self.assertEqual(r['status'],'Revision required')

    def test_unverified_screenshot(self):
        a=model_result()
        a['evidence']='unclear'
        self.ai.return_value=response(a)
        self.assertEqual(review.evaluate(POLICY,payload())['status'],'Manual review')

    def test_partial_scope(self):
        files=source.unpack(bundle())
        files['big.js']=b'a'*80000
        with patch('source.snapshot',return_value=(files,'a'*40)):
            self.assertEqual(review.evaluate(POLICY,payload())['status'],'Manual review')

    def test_mandatory_failure_even_above_threshold(self):
        p=dict(POLICY,checks=POLICY['checks']*10)
        a=model_result()
        a['criteria']=[dict(a['criteria'][0],criterion=i) for i in range(1,11)]
        self.ai.return_value=response(a)
        self.proc.side_effect=[('ok','11800')]*9+[('ok','0')]
        result=review.evaluate(p,payload())
        self.assertGreater(result['score'],90)
        self.assertEqual(result['status'],'Revision required')

    def test_zip_cannot_approve(self):
        r=review.evaluate(POLICY,dict(payload(),archive=base64.b64encode(bundle()).decode()))
        self.assertEqual(r['score'],100)
        self.assertEqual(r['status'],'Manual review')

    def test_bad_archive(self):
        b=io.BytesIO()
        with ZipFile(b,'w') as z:
            z.writestr('../oops','bad')
        with self.assertRaises(source.SourceError):
            source.unpack(b.getvalue())


class Integrations(unittest.TestCase):
    def test_github_redirect_and_commit(self):
        sha='c'*40
        def handle(req):
            if req.url.host=='codeload.github.com':
                self.assertNotIn('authorization',req.headers)
                return httpx.Response(200,content=bundle('repository/'))
            self.assertEqual(req.headers['authorization'],'Bearer dummy')
            if '/commits/' in req.url.path:
                return httpx.Response(200,json={'sha':sha})
            self.assertTrue(req.url.path.endswith(sha))
            return httpx.Response(302,headers={'location':'https://codeload.github.com/example/invoice/zip/'+sha})
        mock=httpx.Client(transport=httpx.MockTransport(handle))
        with patch.dict(os.environ,{'GITHUB_TOKEN':'dummy'}),patch('source.httpx.Client',return_value=mock):
            files,rev=source.snapshot(POLICY,payload())
            self.assertEqual(rev,sha)
            self.assertIn('main.py',files)

    @unittest.skipUnless(os.getenv('LIVE_DOCKER')=='1','requires local Docker images')
    def test_real_container(self):
        with patch.dict(os.environ,{'RUN_DOCKER':'1'}):
            checks,msg=runner.run(source.unpack(bundle()),POLICY)
            self.assertFalse(msg,msg)
            self.assertTrue(checks[0]['passed'],checks)
            checks,msg=runner.run({'main.js':b'console.log(11800)'},dict(POLICY,runtime='node',entry='main.js'))
            self.assertFalse(msg,msg)
            self.assertTrue(checks[0]['passed'],checks)


def sample_pdf():
    raw=b'%PDF-1.4\n1 0 obj<<>>endobj\n2 0 obj<<>>stream\nBT (Calculate 18 percent GST) Tj ET\nendstream\nendobj\ntrailer<<>>\n%%EOF'
    return base64.b64encode(raw).decode()


class TeamAndLocalModel(unittest.TestCase):
    def test_local_base_url_and_pdf_extraction(self):
        sub=dict(payload(),problem_pdf=sample_pdf(),problem_pdf_name='spec.pdf')
        self.assertIn('Calculate 18 percent GST',review.extract_pdf_text(sub['problem_pdf']))
        chat_res=httpx.Response(200,request=httpx.Request('POST','http://127.0.0.1:11434/v1/chat/completions'),
                                json={'choices':[{'message':{'content':json.dumps(model_result())}}]})
        with patch.dict(os.environ,{'RUN_DOCKER':'0','OPENAI_API_KEY':'','OPENAI_BASE_URL':'http://127.0.0.1:11434/v1'}), \
             patch('source.github',return_value=(bundle('repo/'),'d'*40)), \
             patch('review.httpx.post',return_value=chat_res) as ai:
            report=review.evaluate(POLICY,sub)
        self.assertEqual(report['status'],'Manual review')
        self.assertIn('0/1 acceptance checks run (0 passed).',report['summary'])
        sent=json.loads(ai.call_args.kwargs['json']['messages'][1]['content'][0]['text'])
        self.assertIn('Calculate 18 percent GST',sent['problem_pdf_text'])

    def test_multi_reviewer_and_pdf_download(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        with patch.object(storage,'DB',Path(tmp.name)/'app.db'), \
             patch.dict(os.environ,{'RUN_DOCKER':'0','SEND_EMAIL':'0','SECURE_COOKIE':'0','OPENAI_API_KEY':'','WORKERS':'0'}):
            with TestClient(app) as client:
                client.headers.update({'x-reviewflow':'1'})
                with storage.transaction() as db:
                    storage.add_user(db,Account(name='Sreekar',email=ADMIN,password=PW,role='reviewer'),'reviewer')
                self.assertEqual(client.post('/api/login',json={'email':ADMIN,'password':PW}).status_code,200)
                self.assertEqual(client.post('/api/users',json={'name':'Ravi','email':'ravi@example.com','password':PW,'role':'reviewer'}).status_code,200)
                self.assertEqual(client.post('/api/users',json={'name':'Anusha','email':OWNER,'password':PW,'role':'submitter'}).status_code,200)
                self.assertEqual(len(client.get('/api/workspace').json()['reviewers']),2)
                self.assertEqual(client.post('/api/projects',json=POLICY).status_code,200)
                client.post('/api/login',json={'email':OWNER,'password':PW})
                sub=dict(payload(),track='L1 · GenAI & LLM Application Engineering',problem_pdf=sample_pdf(),problem_pdf_name='spec.pdf',archive=base64.b64encode(bundle()).decode())
                self.assertEqual(client.post('/api/projects/1/submit',json=sub).status_code,200)
                worker.work()
                client.post('/api/login',json={'email':'ravi@example.com','password':PW})
                info=client.get('/api/projects/1').json()
                self.assertEqual(info['submission']['track'],'L1 · GenAI & LLM Application Engineering')
                self.assertTrue(info['submission']['hasPdf'])
                pdf_resp=client.get(f"/api/submissions/{info['id']}/pdf")
                self.assertEqual(pdf_resp.status_code,200)
                self.assertTrue(pdf_resp.content.startswith(b'%PDF-'))
                with storage.transaction() as db:
                    recipients={r[0] for r in db.execute('SELECT recipient FROM mail')}
                self.assertIn(ADMIN,recipients)
                self.assertIn('ravi@example.com',recipients)

    def test_remote_worker_lease_and_complete(self):
        import remote_worker
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        with patch.object(storage,'DB',Path(tmp.name)/'app.db'), \
             patch.dict(os.environ,{'RUN_DOCKER':'0','SEND_EMAIL':'0','SECURE_COOKIE':'0','OPENAI_API_KEY':'','OPENAI_BASE_URL':'','WORKERS':'0','WORKER_TOKEN':'secret-worker-token'}):
            with TestClient(app) as client:
                client.headers.update({'x-reviewflow':'1'})
                with storage.transaction() as db:
                    storage.add_user(db,Account(name='Sreekar',email=ADMIN,password=PW,role='reviewer'),'reviewer')
                    storage.add_user(db,Account(name='Anusha',email=OWNER,password=PW,role='submitter'),'submitter')
                client.post('/api/login',json={'email':ADMIN,'password':PW})
                client.post('/api/projects',json=POLICY)
                client.post('/api/login',json={'email':OWNER,'password':PW})
                sub=dict(payload(),archive=base64.b64encode(bundle()).decode())
                client.post('/api/projects/1/submit',json=sub)
                self.assertEqual(client.post('/api/worker/lease',json={}).status_code,403)
                self.assertTrue(remote_worker.run_once(client,'','secret-worker-token'))
                self.assertFalse(remote_worker.run_once(client,'','secret-worker-token'))
                client.post('/api/login',json={'email':ADMIN,'password':PW})
                info=client.get('/api/projects/1').json()
                self.assertEqual(info['status'],'Manual review')
                self.assertIn('0/1 acceptance checks run',info['report']['summary'])


if __name__=='__main__':
    unittest.main()
