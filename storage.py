"""SQLite transactions and local account management."""
import getpass
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from dotenv import load_dotenv
from models import Account

BASE=Path(__file__).resolve().parent
load_dotenv(BASE/'.env')
DB=Path(os.getenv('REVIEW_DB') or BASE/'data'/'review.db').resolve()
SCHEMA="""
CREATE TABLE IF NOT EXISTS users (
 email TEXT PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL, password TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
 digest TEXT PRIMARY KEY, email TEXT NOT NULL REFERENCES users, expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS projects (
 id INTEGER PRIMARY KEY, owner TEXT NOT NULL REFERENCES users, policy TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS submissions (
 id INTEGER PRIMARY KEY, project INTEGER NOT NULL REFERENCES projects, version INTEGER NOT NULL,
 created INTEGER NOT NULL, payload TEXT NOT NULL, status TEXT NOT NULL, report TEXT,
 lease INTEGER, attempts INTEGER DEFAULT 0, UNIQUE(project,version)
);
CREATE TABLE IF NOT EXISTS events (
 id INTEGER PRIMARY KEY, submission INTEGER NOT NULL REFERENCES submissions,
 created INTEGER NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, note TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS mail (
 id INTEGER PRIMARY KEY, submission INTEGER REFERENCES submissions, recipient TEXT NOT NULL,
 subject TEXT NOT NULL, body TEXT NOT NULL, state TEXT NOT NULL, attempts INTEGER DEFAULT 0,
 due INTEGER DEFAULT 0
);
"""


@contextmanager
def transaction():
    db=sqlite3.connect(DB,timeout=10)
    db.row_factory=sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    try:
        db.execute('BEGIN IMMEDIATE')
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init():
    DB.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with transaction() as db:
        db.executescript(SCHEMA)
        if not db.execute('SELECT 1 FROM users').fetchone() and os.getenv('ADMIN_EMAIL') and os.getenv('ADMIN_PASSWORD'):
            add_user(db,Account(email=os.environ['ADMIN_EMAIL'],name=os.getenv('ADMIN_NAME') or 'Sreekar Reddy',
                                password=os.environ['ADMIN_PASSWORD'],role='reviewer'),'reviewer')
    DB.chmod(0o600)


def password_hash(password,salt=None):
    salt=salt or secrets.token_hex(16)
    value=hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=2**15,r=8,p=3,maxmem=128*1024**2)
    return salt+':'+value.hex()


def verify(password,stored):
    return hmac.compare_digest(password_hash(password,stored.split(':')[0]),stored)


def add_user(db,account,role):
    db.execute('INSERT INTO users VALUES(?,?,?,?)',
               (account.email,account.name,role,password_hash(account.password)))


def event(db,sid,actor,action,note=''):
    db.execute('INSERT INTO events(submission,created,actor,action,note) VALUES(?,unixepoch(),?,?,?)',
               (sid,actor,action,note))


def notify(db,sid,recipient,subject,body):
    state='queued' if os.getenv('SEND_EMAIL')=='1' else 'draft'
    db.execute('INSERT INTO mail(submission,recipient,subject,body,state) VALUES(?,?,?,?,?)',
               (sid,recipient,' '.join(subject.splitlines()),body,state))


if __name__=='__main__':
    init()
    print('Create the reviewer account or reset an existing account password.')
    email=input('Account email: ').strip().lower()
    pwd=getpass.getpass('New password (12+ characters): ')
    if pwd!=getpass.getpass('Repeat password: '):
        raise SystemExit('Passwords differ.')
    with transaction() as db:
        user=db.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
        if user:
            if len(pwd)<12 or len(pwd)>200:
                raise SystemExit('Use 12 to 200 characters.')
            db.execute('UPDATE users SET password=? WHERE email=?',(password_hash(pwd),email))
            db.execute('DELETE FROM sessions WHERE email=?',(email,))
        else:
            role=(input('Role [reviewer/submitter] (default reviewer): ').strip().lower() or 'reviewer')
            if role not in ('reviewer','submitter'):
                raise SystemExit('Role must be reviewer or submitter.')
            add_user(db,Account(email=email,name=input('Full name: ').strip() or 'Sreekar Reddy',password=pwd,role=role),role)
    print('Account ready.')
