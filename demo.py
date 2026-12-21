"""Disposable, local-only demo. Never sends credentials, mail, or sources to external services."""
import base64
import io
import os
import secrets
import tempfile
from pathlib import Path
from zipfile import ZipFile
import uvicorn
import storage
import worker
from models import Account, Project, Submission
from storage import add_user, event, transaction

ADMIN='reviewer@example.com'
OWNER='team@example.com'


def example_zip():
    buf=io.BytesIO()
    with ZipFile(buf,'w') as z:
        for name in ('main.py','README.md','tests/test_invoice.py'):
            z.writestr(name,(storage.BASE/'example'/name).read_bytes())
    return buf.getvalue()


def seed(passwords):
    storage.init()
    with transaction() as db:
        for email,name,role in [(ADMIN,'Sreekar Reddy','reviewer'),(OWNER,'Ananya Rao','submitter')]:
            add_user(db,Account(name=name,email=email,password=passwords[email]),role)
        project=Project(name='Invoice IQ',owner=OWNER,repo='https://github.com/example/invoice',
                        runtime='python',entry='main.py',
                        checks=[{'requirement':'Calculate gross paise with 18% tax','stdin':'10000','expected':'11800'},
                                {'requirement':'Handle zero-value invoices','stdin':'0','expected':'0'}])
        db.execute('INSERT INTO projects(owner,policy) VALUES(?,?)',(OWNER,project.model_dump_json()))
        sub=Submission(overview='Calculate invoice totals in paise.',
                       problem='Manual tax calculations introduce rounding errors.',
                       expected='Apply 18% tax and handle zero-value invoices.',
                       current='Positive amounts are reported as working. The team has not verified the zero case.',
                       tests=[{'title':'Standard invoice','want':'11800','got':'11800','result':'Pass'},
                              {'title':'Zero amount','want':'0','got':'Not run','result':'Blocked'}],
                       block='Zero-value test outstanding.',previous=0,
                       archive=base64.b64encode(example_zip()).decode())
        db.execute("INSERT INTO submissions(project,version,created,payload,status) VALUES(1,1,unixepoch(),?,'Queued')",
                   (sub.model_dump_json(),))
        event(db,1,OWNER,'Submitted v1')
    worker.work()


def main():
    os.environ.update(RUN_DOCKER='0',OPENAI_API_KEY='',GITHUB_TOKEN='',SEND_EMAIL='0',
                      SECURE_COOKIE='0',WORKERS='1',DEMO_ONLY='1')
    with tempfile.TemporaryDirectory() as tmp:
        storage.DB=Path(tmp)/'demo.db'
        passwords={email:secrets.token_urlsafe(15) for email in (ADMIN,OWNER)}
        seed(passwords)
        print('\nReviewflow demo at http://127.0.0.1:8000')
        print('Use separate browser profiles for the two roles.\n')
        for email,pwd in passwords.items():
            print(email,pwd)
        print('\nTemporary data is removed when the demo stops. Press Ctrl+C to stop.\n',flush=True)
        uvicorn.run('app:app',host='127.0.0.1',port=8000)


if __name__=='__main__':
    main()
