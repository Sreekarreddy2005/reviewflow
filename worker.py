"""One durable local queue consumer. No remote calls inside DB transactions."""
import json
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from storage import transaction, event, notify
from review import evaluate, feedback

log=logging.getLogger('reviewflow')


def work():
    with transaction() as db:
        row=db.execute("""SELECT s.*,p.policy,p.owner FROM submissions s JOIN projects p ON s.project=p.id
                      WHERE s.status='Queued' OR (s.status='Reviewing' AND s.lease<unixepoch())
                      ORDER BY s.id LIMIT 1""").fetchone()
        if not row:
            return False
        sid=row['id']
        db.execute("UPDATE submissions SET status='Reviewing',lease=unixepoch()+1200,attempts=attempts+1 WHERE id=?",(sid,))
    policy=json.loads(row['policy'])
    try:
        if row['attempts']>=3:
            raise RuntimeError('Repeated worker interruptions')
        report=evaluate(policy,json.loads(row['payload']))
        text=feedback(report)
    except Exception as exc:
        log.warning('Review %s interrupted (%s)',sid,type(exc).__name__)
        text='Agent could not complete verification. Check worker resources and retry.'
        report={'status':'Manual review','score':None,'summary':text,'issues':[],'holds':[text]}
    with transaction() as db:
        changed=db.execute("""UPDATE submissions SET status=?,report=?,lease=NULL
                            WHERE id=? AND status='Reviewing' AND attempts=?""",
                           (report['status'],json.dumps(report),sid,row['attempts']+1))
        if not changed.rowcount:
            return True
        event(db,sid,'Review agent',report['status'],text)
        score=report['score'] if report['score'] is not None else 'Incomplete'
        subject=f"{policy['name']} v{row['version']} · {report['status']}"
        notify(db,sid,row['owner'],subject,f"{subject}\nScore: {score}\n\n{text}\n\nReviewflow")
        if report['status']=='Manual review':
            for reviewer in db.execute("SELECT email FROM users WHERE role='reviewer'"):
                notify(db,sid,reviewer['email'],subject,text)
    return True


def send(row):
    msg=EmailMessage()
    msg['From']=os.environ['SMTP_FROM']
    msg['To']=row['recipient']
    msg['Subject']=row['subject']
    msg.set_content(row['body'])
    implicit=os.getenv('SMTP_SSL')=='1'
    ctx=ssl.create_default_context()
    host=os.environ['SMTP_HOST']
    port=int(os.getenv('SMTP_PORT') or ('465' if implicit else '587'))
    smtp=smtplib.SMTP_SSL(host,port,timeout=15,context=ctx) if implicit else smtplib.SMTP(host,port,timeout=15)
    with smtp:
        if not implicit:
            smtp.starttls(context=ctx)
        if os.getenv('SMTP_USER'):
            smtp.login(os.environ['SMTP_USER'],os.environ['SMTP_PASSWORD'])
        smtp.send_message(msg)


def deliver():
    if os.getenv('SEND_EMAIL')!='1':
        return False
    with transaction() as db:
        row=db.execute("""SELECT * FROM mail WHERE state IN ('queued','sending') AND due<=unixepoch()
                        ORDER BY id LIMIT 1""").fetchone()
        if not row:
            return False
        db.execute("UPDATE mail SET state='sending',due=unixepoch()+300 WHERE id=?",(row['id'],))
    try:
        send(row)
        status='sent'
    except Exception as exc:
        log.warning('Mail %s failed (%s)',row['id'],type(exc).__name__)
        status='failed' if row['attempts']>=2 else 'queued'
    with transaction() as db:
        db.execute('UPDATE mail SET state=?,attempts=attempts+1,due=unixepoch()+? WHERE id=?',
                   (status,60*(row['attempts']+1),row['id']))
    return True


def loop(stop,handler):
    while not stop.is_set():
        try:
            if handler():
                continue
        except Exception as exc:
            log.warning('Worker error (%s)',type(exc).__name__)
        stop.wait(2)
