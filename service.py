import asyncio
import hashlib
import logging
import os
import secrets
import smtplib
from contextlib import asynccontextmanager, suppress
from datetime import date
from email.message import EmailMessage
from pathlib import Path
from typing import Literal
from urllib.parse import quote, urlsplit

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.staticfiles import StaticFiles
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

import intake
import website_monitor
from review_routing import REVIEWERS,review_account,review_message,review_recipient


def connect():
    return psycopg.connect(os.environ['DATABASE_URL'], row_factory=dict_row)


def audit(db, finding, actor, kind, **detail):
    db.execute('INSERT INTO events(finding_id,actor,kind,detail) VALUES (%s,%s,%s,%s)',
               (finding, actor, kind, Jsonb(jsonable_encoder(detail))))


def queue_mail(db, finding, kind, recipient, subject, body):
    link = os.environ['APP_URL'].rstrip('/') + '/?finding=' + quote(finding, safe='')
    db.execute('INSERT INTO outbox(finding_id,kind,recipient,subject,body) VALUES (%s,%s,%s,%s,%s)',
               (finding, kind, recipient, subject, body + '\n\nOpen in review desk (sign-in required): ' + link))
    audit(db, finding, 'system', 'mail queued', purpose=kind, recipient=recipient)


def request_review(db,finding):
    dept=finding['review_department'];recipient=review_recipient(dept);kind='review:r'+str(finding['rev'])
    body,html=review_message(finding)
    item=db.execute('''INSERT INTO outbox(finding_id,kind,recipient,subject,body,html_body) VALUES (%s,%s,%s,%s,%s,%s)
        ON CONFLICT(finding_id,kind) DO NOTHING RETURNING id''',(finding['id'],kind,recipient,f"[{dept or 'Compliance'}] Review needed: {finding['id']} · revision {finding['rev']}",body,html)).fetchone()
    if item:audit(db,finding['id'],'system','mail queued',purpose='officer review',recipient=recipient,revision=finding['rev'])


def publish_draft(db, fields, department=None):
    created = db.execute('''INSERT INTO findings(id,citation,quote,control,evidence,summary,action,severity,regulatory_deadline,owner_id,review_department)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(id) DO NOTHING RETURNING *''', (*fields,department)).fetchone()
    if created:
        audit(db, created['id'], 'intake', 'draft received', draft=created)
        request_review(db,created)


def initialize():
    with connect() as db:
        db.execute(Path('schema.sql').read_text())
        for entry in intake.CATALOG.values():
            db.execute('UPDATE sources SET department=%s WHERE department IS NULL AND origin=%s',(entry['number'].split('/')[0],entry['url']))
        db.execute('''UPDATE findings f SET review_department=s.department FROM sources s WHERE f.source_id=s.id
            AND f.review_department IS NULL AND s.department IN ('RBI','SEBI','IRDAI')''')
        db.execute("UPDATE outbox SET cancelled_at=now() WHERE kind='review' AND sent_at IS NULL AND cancelled_at IS NULL")
        for finding in db.execute("""SELECT f.* FROM findings f WHERE state='pending' AND NOT EXISTS
            (SELECT 1 FROM outbox o WHERE o.finding_id=f.id AND o.kind='review:r'||f.rev::text)""").fetchall():request_review(db,finding)
        for item in intake.REGISTER['items']:
            db.execute('INSERT INTO control_assets VALUES (%s,%s,%s,%s,%s) ON CONFLICT(id) DO UPDATE SET content=excluded.content,policy=excluded.policy,system_name=excluded.system_name,owner_id=excluded.owner_id',(item['control'],item['policy'],item['system'],item['owner'],Jsonb(item)))
        publish_draft(db, ('DEMO-01','Fictional circular A · §4.2 · p. 1', 'Record a second operator’s approval before activating any threshold change.',
            'C-101 · POS switch changes', 'The operator tests the new threshold and records the result.',
            'The control records testing but does not require independent approval.', 'Add a second-operator approval step to C-101 before activation.',
            'medium','Before activating a threshold change','ops'))
        publish_draft(db, ('DEMO-02','Fictional circular B · §2 · p. 1','Report qualifying incidents within 24 hours of detection.',
            'C-202 · Incident reporting','The incident register uses a 48-hour reporting target after detection.',
            'The reporting target is 48 hours; the cited requirement is 24.', 'Update C-202 and its reporting timer to 24 hours from detection.',
            'high','24 hours after incident detection','security'))


def deliver():
    with connect() as db:
        item = db.execute('''SELECT * FROM outbox WHERE sent_at IS NULL AND cancelled_at IS NULL AND next_try<=now()
            ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED''').fetchone()
        if not item:
            return False
        message = EmailMessage()
        message['From'] = 'review-desk@example.test'
        message['To'], message['Subject'] = item['recipient'], item['subject']
        message['Message-ID'] = f"<workflow-{item['id']}@review.example.test>"
        message.set_content(item['body'])
        if item['html_body']:message.add_alternative(item['html_body'],subtype='html')
        try:
            with smtplib.SMTP('mailpit', 1025, timeout=4) as smtp:
                smtp.send_message(message)
        except (OSError, smtplib.SMTPException) as error:
            delay = min(60, 2 ** min(6, item['attempts'] + 1))
            db.execute("UPDATE outbox SET attempts=attempts+1,next_try=now()+(%s * interval '1 second') WHERE id=%s", (delay,item['id']))
            audit(db, item['finding_id'], 'mailer', 'mail retry scheduled', purpose=item['kind'], error=type(error).__name__)
        else:
            db.execute('UPDATE outbox SET sent_at=now(),attempts=attempts+1 WHERE id=%s', (item['id'],))
            audit(db, item['finding_id'], 'mailer', 'mail accepted by Mailpit', purpose=item['kind'], recipient=item['recipient'])
        return True


async def dispatch():
    while True:
        try:
            if await asyncio.to_thread(deliver):
                continue
        except psycopg.Error:
            logging.warning('Mail worker will retry database connection')
        await asyncio.sleep(1)


@asynccontextmanager
async def lifespan(app):
    await asyncio.to_thread(initialize)
    worker = asyncio.create_task(dispatch())
    websites=asyncio.create_task(website_monitor.monitor(connect))
    try:
        yield
    finally:
        worker.cancel()
        websites.cancel()
        with suppress(asyncio.CancelledError):await websites
        with suppress(asyncio.CancelledError):
            await worker


app = FastAPI(title='Control owner handoff', lifespan=lifespan)


class Persona(BaseModel):
    username: Literal['officer','rbi_officer','sebi_officer','irdai_officer','ops','security']


class Login(Persona):
    password: str = Field(max_length=256)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def demo_available(request):
    if os.getenv('DEMO_PERSONA_LOGIN','false').lower()!='true':
        return False
    configured=urlsplit(os.environ['APP_URL'])
    local_hosts=('localhost','127.0.0.1','::1')
    try:
        return (configured.hostname in local_hosts and request.url.hostname in local_hosts
                and request.url.scheme==configured.scheme and request.url.port==configured.port)
    except ValueError:
        return False


@app.get('/api/login-options')
def login_options(request: Request):
    return {'demo_personas':demo_available(request)}


def start_session(username, response, demo=False):
    token = secrets.token_urlsafe(32)
    with connect() as db:
        db.execute("INSERT INTO sessions(token_hash,username,expires,demo) VALUES (%s,%s,now()+interval '8 hours',%s)", (digest(token),username,demo))
    response.set_cookie('session', token, httponly=True, samesite='strict', max_age=28800)
    return {'user': username}


@app.post('/api/login')
def login(data: Login, response: Response):
    expected=os.getenv(data.username.upper()+'_PASSWORD')
    if not expected or not secrets.compare_digest(data.password.encode(),expected.encode()):
        raise HTTPException(401, 'Incorrect login')
    return start_session(data.username,response)


@app.post('/api/demo-login')
def demo_login(data: Persona, request: Request, response: Response):
    if not demo_available(request):
        raise HTTPException(403,'Demo sign-in is disabled. Use a password.')
    if request.headers.get('origin')!=f'{request.url.scheme}://{request.url.netloc}':
        raise HTTPException(403,'Select a person from the local workspace.')
    return start_session(data.username,response,demo=True)


def identity(request: Request):
    with connect() as db:
        user = db.execute('SELECT username,demo FROM sessions WHERE token_hash=%s AND expires>now()',
                          (digest(request.cookies.get('session','')),)).fetchone()
    if not user or (user['demo'] and not demo_available(request)):
        raise HTTPException(401, 'Sign in to the review desk')
    return user['username']


@app.post('/api/logout')
def logout(request: Request, response: Response):
    with connect() as db:
        db.execute('DELETE FROM sessions WHERE token_hash=%s', (digest(request.cookies.get('session','')),))
    response.delete_cookie('session')
    return {'ok': True}


@app.get('/api/desk')
def desk(user=Depends(identity)):
    with connect() as db:
        rows = db.execute('''SELECT f.*,t.state AS task_state,s.title AS source_title FROM findings f
            LEFT JOIN tasks t ON f.id=t.finding_id LEFT JOIN sources s ON s.id=f.source_id
            WHERE %s OR lower(f.review_department)||'_officer'=%s OR t.owner_id=%s ORDER BY f.source_id IS NULL, f.citation, f.id''', (user=='officer',user,user)).fetchall()
        for row in rows:
            row['events'] = db.execute('SELECT actor,kind,detail,at FROM events WHERE finding_id=%s ORDER BY id', (row['id'],)).fetchall()
            row['can_review']=user==review_account(row['review_department'])
            row['mail'] = db.execute('SELECT kind,recipient,attempts,sent_at FROM outbox WHERE finding_id=%s AND cancelled_at IS NULL ORDER BY id', (row['id'],)).fetchall()
        return {'user':user,'azure':intake.azure_ready(),'langwatch_configured':intake.export_enabled,'owners':db.execute('SELECT * FROM owners ORDER BY team').fetchall(), 'findings':rows}


class Review(BaseModel):
    revision: int = Field(ge=1)
    decision: Literal['edit','approve','reject']
    owner: str | None = Field(default=None, max_length=64)
    action: str = Field(max_length=2500)
    summary: str = Field(max_length=2500)
    target: date | None = None
    note: str = Field(max_length=1000,default='')
    verdict: Literal['gap','partial','covered','clarify'] | None = None
    actor: str | None = Field(default=None,max_length=700)
    trigger: str | None = Field(default=None,max_length=700)
    deadline: str | None = Field(default=None,max_length=700)
    rechecked: bool = False
    channel: Literal['desk','email_button']='desk'


@app.post('/api/findings/{finding}/review')
def review(finding: str, form: Review, user=Depends(identity)):
    if user not in ('officer',*REVIEWERS.values()):
        raise HTTPException(403,'Officer sign-off required')
    with connect() as db:
        old = db.execute('SELECT * FROM findings WHERE id=%s FOR UPDATE',(finding,)).fetchone()
        if not old:
            raise HTTPException(404,'Unknown finding')
        if user!=review_account(old['review_department']):
            raise HTTPException(403,'Only the assigned department officer can decide this finding.')
        if old['rev'] != form.revision or old['state'] != 'pending':
            raise HTTPException(409,'This revision is no longer pending. Refresh before reviewing.')
        if form.decision in ('approve','reject') and not form.note.strip():
            raise HTTPException(422,'Enter a review comment before approving or rejecting this finding.')
        owner = db.execute('SELECT * FROM owners WHERE id=%s', (form.owner,)).fetchone()
        info=dict(old['analysis']);kind=form.verdict or info.get('verdict','gap');needs_task=kind in ('partial','gap')
        if form.decision != 'reject':
            if not form.summary.strip() or (form.decision=='approve' and needs_task and (not owner or not form.action.strip())):
                raise HTTPException(422,'Provide an interpretation; remediation requires an owner and an action.')
            if old['source_id'] and kind!=info.get('verdict') and not form.note.strip():
                raise HTTPException(422,'Explain the changed interpretation in the review note.')
            if form.decision=='approve' and (kind=='clarify' or old['source_id'] and not all(info['checks'].values())):
                raise HTTPException(422,'Resolve uncertainty before approval. If a source citation failed, reject the finding and reprocess the source.')
            fields={field:getattr(form,field).strip() for field in ('actor','trigger','deadline') if getattr(form,field) is not None}
            changed_fields=any(info.get(field)!=value for field,value in fields.items())
            if old['source_id'] and (form.summary.strip()!=old['summary'] or form.action.strip()!=old['action'] or kind!=info.get('verdict') or changed_fields):
                if form.decision=='approve':raise HTTPException(422,'Save the edited draft, then review the revised evidence before approving.')
                info.update(fields,evaluation=None,verification_score=None,score_status='Officer edit: re-evaluation required',verdict=kind,needs_recheck=True)
            if form.decision=='approve' and info.get('needs_recheck'):
                if not form.rechecked:raise HTTPException(422,'Confirm that you rechecked the revised interpretation against its source before sign-off.')
                info['needs_recheck']=False
                audit(db,finding,user,'revised evidence rechecked',revision=old['rev'])
        state = {'edit':'pending','approve':'approved','reject':'rejected'}[form.decision]
        if form.decision=='reject':
            new = db.execute('UPDATE findings SET state=%s, rev=rev+1 WHERE id=%s RETURNING *',(state,finding)).fetchone()
        else:
            new = db.execute('''UPDATE findings SET state=%s,rev=rev+1,owner_id=%s,action=%s,summary=%s,target=%s,analysis=%s,regulatory_deadline=%s
                WHERE id=%s RETURNING *''', (state,form.owner,form.action.strip(),form.summary.strip(),form.target,Jsonb(info),info.get('deadline',old['regulatory_deadline']),finding)).fetchone()
        audit(db, finding, user, 'review '+form.decision, before=old, after=new, note=form.note.strip(),channel=form.channel,department=old['review_department'])
        if state=='pending':request_review(db,new)
        if state in ('approved','rejected'):
            db.execute('UPDATE finding_controls SET state=%s WHERE finding_id=%s',(state,finding))
        if state=='approved' and needs_task:
            db.execute('INSERT INTO tasks(finding_id,owner_id,action,target) VALUES (%s,%s,%s,%s)',
                       (finding,new['owner_id'],new['action'],new['target']))
            audit(db, finding, user, 'task assigned', owner=owner['team'], action=new['action'], target=new['target'])
            body = (f"Owner: {owner['team']}\nAction: {new['action']}\nSeverity: {new['severity']}\nSource: {new['citation']}\n"
                    f"Regulatory timing: {new['regulatory_deadline']}\nInternal target: {new['target'] or 'Not set'}")
            queue_mail(db, finding, 'assignment',owner['email'],f'Assigned: {finding}',body)
        return {'state':state, 'revision':new['rev']}


class Progress(BaseModel):
    state: Literal['in progress','completed']
    note: str = Field(max_length=1000)


@app.post('/api/tasks/{finding}/progress')
def progress(finding: str, data: Progress, user=Depends(identity)):
    with connect() as db:
        task = db.execute('SELECT * FROM tasks WHERE finding_id=%s AND owner_id=%s FOR UPDATE',(finding,user)).fetchone()
        if not task:
            raise HTTPException(404,'No assigned task for this account')
        expected = {'in progress':'assigned','completed':'in progress'}[data.state]
        if task['state']!=expected:
            raise HTTPException(409,'Task already updated or transition out of order')
        if data.state=='completed' and not data.note.strip():
            raise HTTPException(422,'Describe the remediation before completing the task')
        db.execute('UPDATE tasks SET state=%s WHERE finding_id=%s',(data.state,finding))
        audit(db, finding, user, 'task '+data.state, before=expected, after=data.state, note=data.note.strip())
        return {'state':data.state}


intake.install(app,connect,identity,publish_draft,audit)
website_monitor.install(app,connect,identity)
app.mount('/', StaticFiles(directory='dist',html=True), name='ui')
