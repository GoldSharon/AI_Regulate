import asyncio
import json
import os
import re
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import PlainTextResponse
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool
from starlette.concurrency import run_in_threadpool

from analysis_engine import CATALOG, REGISTER, MAX_BYTES, azure_ready, compare_previous, convert_pdf, evaluate, evaluate_excerpt, evaluate_schema_classification, index_candidates, key, live_extract, local_extract, pages_to_markdown, retrieve_policy_passages, structured, verify, words
from review_routing import review_account
from tracing import Run,export_enabled,preview,trace_io,trace_retrieval,verify_remote


Mode=Literal['local','azure']


def score_summary(scores):
    return {name:scores[name] for name in ('ragas','deepeval','score','rubric')} if scores else None


class PolicyAnswer(BaseModel):
    answer: str
    section: str
    quote: str


class Question(BaseModel):
    question: str = Field(min_length=3,max_length=800)
    mode: Mode = 'local'
    evaluate_answer: bool = True
    previous_section: str = Field(default='',max_length=80)


class SchemaFieldDecision(BaseModel):
    table_name: str
    column_name: str
    signal: Literal['Contact information','Possible identifier','No schema signal','Unclear']
    reason: str


class SchemaClassification(BaseModel):
    fields: list[SchemaFieldDecision]


class PostgreSQLConnection(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    host: str = Field(min_length=1, max_length=253, pattern=r'^[A-Za-z0-9._-]+$')
    port: int = Field(default=5432, ge=1, le=65535)
    database: str = Field(min_length=1, max_length=128)
    username: str = Field(min_length=1, max_length=128)
    password: SecretStr = Field(min_length=1, max_length=1024)
    schema_name: str = Field(default='public', min_length=1, max_length=128, pattern=r'^[A-Za-z_][A-Za-z0-9_$-]*$')
    sslmode: Literal['disable','prefer','require','verify-ca','verify-full'] = 'prefer'


def install(app,connect,identity,publish,audit):
    router=APIRouter(prefix='/api')

    def officer(user=Depends(identity)):
        if user!='officer': raise HTTPException(403,'Compliance officer required')
        return user

    @contextmanager
    def track(agent,actor,inputs):
        with Run(agent,inputs) as run:
            try: yield run
            except HTTPException as problem:
                problem.headers={**(problem.headers or {}),'X-Agent-Trace-Id':run.id}
                raise
            finally:
                with connect() as db:
                    db.execute('INSERT INTO run_log(id,agent,actor,steps,export_requested) VALUES (%s,%s,%s,%s,%s)',(run.id,agent,actor,Jsonb(run.steps),export_enabled))

    @router.get('/agent-runs/{identifier}/langwatch')
    def verify_trace(identifier:str,user=Depends(identity)):
        with connect() as db:
            row=db.execute("SELECT export_requested FROM run_log WHERE id=%s AND (actor=%s OR %s='officer')",(identifier,user,user)).fetchone()
        if not row:raise HTTPException(404,'Run unavailable to this account.')
        return {'status':'local_only'} if row['export_requested'] is False else verify_remote(identifier)

    def ingest(run,raw,title,origin,mode,previous,issued_on=None,department=None,business_unit=None):
        if mode=='azure' and not azure_ready(): raise HTTPException(503,'Configure Azure on the server first.')
        fingerprint=key(raw); source=key(f'{fingerprint}|{mode}|{previous or ""}|v1'.encode())
        known=next((entry for entry in CATALOG.values() if entry['sha256']==fingerprint),None)
        share_draft_previews=bool(known) and not previous
        citation_title=(known['number']+' · '+known['title']) if known else title
        if known:
            issued_on=issued_on or date.fromisoformat(known['issued'])
            regulator=known['number'].split('/')[0]
            if department and department!=regulator:raise HTTPException(422,f'This catalog circular belongs to {regulator}.')
            department=regulator
            if origin!='Officer upload':title=citation_title
        if not department:raise HTTPException(422,'Choose RBI, SEBI or IRDAI so the finding reaches the right officer.')
        source_input={'source':known['number']+' · '+known['title'] if known else 'Private PDF upload','sha256':fingerprint,'bytes':len(raw),'mode':mode,'comparison_requested':bool(previous)}
        trace_io(run.root,inputs=source_input)
        with connect() as db:
            with run.stage('source.deduplicate',inputs={'source_id':source}) as span:
                db.execute('SELECT pg_advisory_xact_lock(%s)',(int(source[:15],16),))
                existing=db.execute('SELECT department FROM sources WHERE id=%s',(source,)).fetchone()
                if existing and existing['department']!=department:raise HTTPException(409,'This source already exists with a different receiving department.')
                duplicate=bool(existing)
                span.set_attribute('source.duplicate',duplicate)
                trace_io(span,outputs={'duplicate':duplicate})
            run.root.set_attribute('agent.mode',mode)
            if duplicate:
                ids=db.execute('SELECT id FROM findings WHERE source_id=%s ORDER BY id',(source,)).fetchall()
                trace_io(run.root,outputs={'status':'already ingested','existing_findings':len(ids),'finding_ids':[row['id'] for row in ids[:10]]})
                return {'source':source,'findings':[row['id'] for row in ids],'duplicate':True,**run.receipt()}
            prior=[]
            if previous:
                prior_row=db.execute('SELECT pages FROM sources WHERE id=%s',(previous,)).fetchone()
                if not prior_row: raise HTTPException(422,'Choose an existing comparison document.')
                prior=prior_row['pages']
            with run.stage('source.pdf_to_markdown',inputs=source_input) as span:
                pages,markdown,chunks=convert_pdf(raw)
                parsed={'format':'markdown','sha256':key(markdown.encode()),'pages':len(pages),'clauses':len(chunks),'first_references':[{'page':item['page'],'ref':item['ref']} for item in chunks[:5]]}
                trace_io(span,outputs=parsed)
            with run.stage('extract.map.draft',inputs=parsed) as span:
                results=live_extract(chunks,[{'page':page['page'],'text':page['text']} for page in prior],run,share_draft_previews) if mode=='azure' else local_extract(chunks,next((slug for slug,item in CATALOG.items() if item==known),''))
                trace_io(span,outputs={'proposed_obligations':len(results),'verdicts':[draft.verdict for _,draft in results[:10]]})
            if not results: raise HTTPException(422,'No candidate obligations extracted. Nothing was committed; review the document or try a different analysis mode.')
            db.execute('INSERT INTO sources(id,title,origin,mode,predecessor,pdf,pages,markdown,issued_on,department,business_unit) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',(source,title,origin,mode,previous,raw,Jsonb(pages),markdown,issued_on,department,business_unit))
            ids=[];review_items=[]
            with run.stage('validate.citations_and_route',inputs={'candidates':len(results),'require_officer_review':True}) as span:
                for clause,draft in results:
                    draft=compare_previous(clause,draft,prior)
                    draft,controls,checks=verify(clause,draft,prior)
                    identifier='F-'+key(f"{source}|{clause['page']}|{clause['ref']}|{draft.quote}|{draft.obligation}".encode())[:16]
                    if identifier in ids:continue
                    ids.append(identifier)
                    info={**draft.model_dump(),'page':clause['page'],'ref':clause['ref'],'checks':checks,'links':controls,'trace':run.id,'review_mode':mode,
                          'source_sha256':fingerprint,'comparison':previous,'verdict':draft.verdict,'evaluation':None,'score_status':'Not evaluated','export_requested':export_enabled}
                    signals={'regulatory quote verified':checks['source_quote'],'internal control evidence linked':bool(controls) and checks['control_ids'],
                             'actor explicitly identified':bool(draft.actor) and not re.search('verify|not stated|unknown',draft.actor,re.I),
                             'timing explicitly identified':bool(draft.deadline) and not re.search('verify|not stated|unknown',draft.deadline,re.I)}
                    info['verification_score']={'score':25*sum(signals.values()),'signals':signals} if all(checks.values()) else None
                    info['vector_candidates']=index_candidates(db,identifier,draft.quote) if mode=='azure' else []
                    if len(review_items)<5:
                        review_items.append({'id':identifier,'page':clause['page'],'clause':clause['ref'],'citation_verified':checks['source_quote'],'verdict':draft.verdict,'severity':draft.severity,'controls':[item['control'] for item in controls],'vector_candidates':info['vector_candidates'],**({'obligation':preview(draft.obligation),'proposed_action':preview(draft.action)} if share_draft_previews else {})})
                    citation=f"{citation_title} · {clause['ref']} · p. {clause['page']}"
                    fields=(identifier,citation,draft.quote,', '.join(item['control'] for item in controls) or 'No confirmed match',
                        '\n'.join(item['evidence'] for item in controls) or 'No supporting control identified in the supplied register.',
                        draft.summary,draft.action,draft.severity,draft.deadline,controls[0]['owner'] if controls else None)
                    publish(db,fields,department)
                    for item in controls:
                        db.execute("INSERT INTO finding_controls VALUES (%s,%s,'suggested')",(identifier,item['control']))
                    db.execute('UPDATE findings SET source_id=%s,analysis=%s WHERE id=%s',(source,Jsonb(info),identifier))
                    audit(db,identifier,'intake','evidence checked',checks=checks,verdict=draft.verdict,trace=run.id)
                outcome={'status':'pending officer review','total_findings':len(ids),'findings_preview':review_items}
                trace_io(span,outputs=outcome)
            run.root.set_attribute('findings.count',len(ids))
            trace_io(run.root,outputs=outcome)
            return {'source':source,'findings':ids,'duplicate':False,**run.receipt()}

    @router.get('/library')
    def library(user=Depends(officer)):
        with connect() as db:
            docs=db.execute('''SELECT s.id,s.title,s.mode,s.origin,s.created,s.issued_on,s.department,s.business_unit,count(f.id) AS findings FROM sources s LEFT JOIN findings f ON s.id=f.source_id GROUP BY s.id ORDER BY s.created DESC''').fetchall()
            runs=db.execute('SELECT * FROM run_log ORDER BY recorded DESC LIMIT 12').fetchall()
            scan=db.execute('SELECT * FROM scan_summaries ORDER BY id DESC LIMIT 1').fetchone()
            checks=db.execute('SELECT * FROM catalog_checks ORDER BY id DESC LIMIT 30').fetchall()
            websites=db.execute('SELECT * FROM regulator_websites ORDER BY id').fetchall()
        return {'catalog':CATALOG,'sources':docs,'register':REGISTER,'runs':runs,'scan':scan,'checks':checks,'websites':websites,'azure':azure_ready(),'langwatch_configured':export_enabled}

    @router.post('/sources/catalog/{slug}')
    def from_catalog(slug:str, mode:Mode='local', fetch:bool=False, previous:str|None=None,user=Depends(officer)):
        request_info={'catalog':slug if slug in CATALOG else 'unknown','mode':mode,'fetch':fetch}
        with track('regulatory-change',user,request_info) as run:
            with run.stage('source.fetch_regulator' if fetch else 'source.read_archive',inputs=request_info) as span:
                entry,raw=catalog_bytes(slug,fetch)
                trace_io(span,outputs={'circular':entry['number'],'verified_bytes':len(raw)})
            return ingest(run,raw,entry['title'],entry['url'],mode,previous)

    def catalog_bytes(slug,fetch):
        entry=CATALOG.get(slug)
        if not entry:raise HTTPException(404,'Unknown catalog source')
        if fetch:
            try:
                with httpx.stream('GET',entry['url'],timeout=18,follow_redirects=False) as result:
                    result.raise_for_status();raw=bytearray()
                    for chunk in result.iter_bytes():
                        raw.extend(chunk)
                        if len(raw)>MAX_BYTES:raise HTTPException(422,'Remote document exceeds demo size limit.')
                raw=bytes(raw)
                if key(raw)!=entry['sha256']:raise HTTPException(409,'Publisher content changed. Inspect the new PDF and upload it separately.')
            except (httpx.HTTPError,HTTPException) as problem:
                outcome=problem.detail if isinstance(problem,HTTPException) else 'Could not fetch this official URL. Try the bundled snapshot.'
                with connect() as db:db.execute('INSERT INTO catalog_checks(slug,outcome) VALUES (%s,%s)',(slug,outcome))
                if isinstance(problem,HTTPException):raise
                raise HTTPException(502,outcome) from None
            with connect() as db:db.execute('INSERT INTO catalog_checks(slug,outcome) VALUES (%s,%s)',(slug,'Verified against the archived PDF'))
        else:
            raw=Path('data/circulars',slug+'.pdf').read_bytes()
            if key(raw)!=entry['sha256']: raise HTTPException(500,'Bundled snapshot integrity check failed.')
        return entry,raw

    @router.post('/sources/upload')
    async def upload(request:Request,title:str='Uploaded circular',mode:Mode='local',previous:str|None=None,issued_on:date|None=None,department:Literal['RBI','SEBI','IRDAI']|None=None,business_unit:str='',user=Depends(officer)):
        request_info={'source':'PDF upload','mode':mode,'department':department}
        with track('regulatory-change',user,request_info) as run:
            with run.stage('source.receive_upload',inputs=request_info) as span:
                title=title.strip();business_unit=business_unit.strip()
                if not 1<=len(title)<=160:raise HTTPException(422,'Enter a document title of 1 to 160 characters.')
                if len(business_unit)>120:raise HTTPException(422,'Business unit must be at most 120 characters.')
                raw=bytearray()
                async for chunk in request.stream():
                    raw.extend(chunk)
                    if len(raw)>MAX_BYTES:raise HTTPException(413,'6 MiB upload limit exceeded.')
                trace_io(span,outputs={'received_bytes':len(raw)})
            return await run_in_threadpool(ingest,run,bytes(raw),title,'Officer upload',mode,previous,issued_on,department,business_unit or None)

    @router.get('/sources/{source}/{asset}')
    def original(source:str,asset:Literal['pdf','markdown'],user=Depends(identity)):
        columns='pdf' if asset=='pdf' else 'markdown,CASE WHEN markdown IS NULL THEN pages END AS pages'
        with connect() as db:
            item=db.execute(f'''SELECT {columns} FROM sources WHERE id=%s AND (%s OR lower(department)||'_officer'=%s OR EXISTS(SELECT 1 FROM findings f JOIN tasks t ON f.id=t.finding_id WHERE f.source_id=sources.id AND t.owner_id=%s))''',(source,user=='officer',user,user)).fetchone()
        if not item:raise HTTPException(404,'Source unavailable to this account.')
        if asset=='markdown':
            return Response(item['markdown'] or pages_to_markdown(item['pages']),media_type='text/markdown',headers={'Content-Disposition':'attachment; filename="circular.md"','X-Content-Type-Options':'nosniff','Cache-Control':'private, no-store'})
        return Response(bytes(item['pdf']),media_type='application/pdf',headers={'Content-Disposition':'inline; filename="circular.pdf"','X-Content-Type-Options':'nosniff','Cache-Control':'private, no-store'})

    @router.post('/findings/{finding}/evaluate')
    def quality(finding:str,user=Depends(officer)):
        if not azure_ready():raise HTTPException(503,'Trust scoring requires configured Azure judges. No score was recorded.')
        with connect() as db:
            row=db.execute('SELECT * FROM findings WHERE id=%s',(finding,)).fetchone()
        if not row or not row['source_id']:raise HTTPException(422,'Ingest an evidence-backed finding first.')
        info=row['analysis'];
        if not all(info['checks'].values()):raise HTTPException(422,'Correct the citation or reference before scoring.')
        evaluation_input={'finding':row['id'],'revision':row['rev'],'verified_source':True,'mapped_controls':len(info['links'])}
        with track('finding-evaluation',user,evaluation_input) as run:
            with run.stage('ragas.deepeval','evaluation',evaluation_input) as span:
                answer=json.dumps({field:row[field] for field in ['summary','action','regulatory_deadline','severity']}|{'verdict':info['verdict']})
                try:scores=asyncio.run(evaluate('Does the finding accurately compare the obligation with the supplied internal evidence?',answer,[row['quote']]+[text for link in info['links'] for text in [link['policy_text'],link['evidence']]],trace_input=evaluation_input))
                except Exception as error:raise HTTPException(502,'Evaluation unavailable ('+type(error).__name__+'). No score was substituted.') from None
                span.set_attribute('trust.score',scores['score']);span.set_attribute('ragas.faithfulness',scores['ragas']);span.set_attribute('deepeval.quality',scores['deepeval'])
                trace_io(span,outputs=score_summary(scores))
            with connect() as db:
                info.update(evaluation={**scores,**run.receipt()},score_status='Evaluated')
                result=db.execute('UPDATE findings SET analysis=%s WHERE id=%s AND rev=%s',(Jsonb(info),finding,row['rev']))
                if result.rowcount!=1:raise HTTPException(409,'The finding changed; re-evaluate its latest revision.')
                audit(db,finding,user,'trust evaluated',trace=run.id,scores=scores,revision=row['rev'])
            trace_io(run.root,outputs=score_summary(scores))
        return scores

    @router.get('/departments/{department}/policies')
    def department_policies(department:Literal['RBI','SEBI','IRDAI'],user=Depends(identity)):
        if user not in ('officer',review_account(department)):
            raise HTTPException(403,'This department is not assigned to your account.')
        with connect() as db:
            requirements=db.execute('''SELECT 'regulatory_requirement' AS kind,f.id AS finding_id,
                COALESCE(s.title,f.citation) AS title,COALESCE(NULLIF(f.analysis->>'obligation',''),f.quote) AS text,
                f.citation,f.control,f.analysis->>'verdict' AS coverage,o.team AS owner,t.state AS task_state,
                approval.actor AS approved_by,approval.at AS approved_at,approval.detail->>'note' AS approval_note
                FROM findings f LEFT JOIN sources s ON s.id=f.source_id LEFT JOIN owners o ON o.id=f.owner_id
                LEFT JOIN tasks t ON t.finding_id=f.id LEFT JOIN LATERAL (
                    SELECT actor,at,detail FROM events WHERE finding_id=f.id AND kind='review approve'
                    ORDER BY id DESC LIMIT 1) approval ON true
                WHERE f.review_department=%s AND f.state='approved'
                ORDER BY approval.at DESC NULLS LAST,f.id''',(department,)).fetchall()
            handbook=db.execute('''SELECT 'handbook_section' AS kind,a.policy AS section,a.content->>'policy_title' AS title,
                a.content->>'policy_text' AS text,a.content->'policy_departments' AS departments,
                a.id AS control,a.system_name AS system,o.team AS owner
                FROM control_assets a JOIN owners o ON o.id=a.owner_id
                WHERE a.content->>'policy_status'='approved' AND (a.content->'policy_departments') ? %s
                ORDER BY a.policy,a.id''',(department,)).fetchall()
            return requirements+handbook

    @router.get('/handbook/sections/{control}',response_class=PlainTextResponse)
    def handbook_section(control:str,user=Depends(identity)):
        with connect() as db:
            item=db.execute("SELECT policy,content->>'policy_text' AS policy_text FROM control_assets WHERE id=%s AND content->>'policy_status'='approved'",(control,)).fetchone()
        if not item:raise HTTPException(404,'Handbook section not found.')
        return f"Approved demo staff handbook · {item['policy']}\n\n{item['policy_text']}\n"

    @router.post('/policy-qa')
    def policy_qa(form:Question,user=Depends(identity)):
        request_info={'question':preview(form.question),'question_characters':len(form.question),'mode':form.mode,'evaluate':form.evaluate_answer}
        with track('policy-qa',user,request_info) as run:
            if form.mode=='azure' and not azure_ready():raise HTTPException(503,'Live AI is not configured. Use handbook lookup for a locally scored excerpt.')
            run.root.set_attribute('agent.mode',form.mode)
            with run.stage('retrieve.approved_handbook','rag',request_info) as span:
                with connect() as db:
                    rows=db.execute("SELECT id AS control,policy,system_name AS system,owner_id AS owner,content FROM control_assets WHERE content->>'policy_status'='approved' ORDER BY policy").fetchall()
                    catalogue=[{'section':item['policy'],'text':item['content']['policy_text'],
                                'url':'/api/handbook/sections/'+item['control'],'control':item['control'],
                                'system':item['system'],'owner':item['owner']} for item in rows]
                    passages=retrieve_policy_passages(db,form.question,catalogue)
                previous=next((item['section'] for item in catalogue if item['section']==form.previous_section),'')
                prior=next((item for item in catalogue if item['section']==previous),None)
                if prior and not any(item['section']==previous for item in passages):passages.append({**prior,'retrieval':{'method':'conversation_reference'}})
                sections={'sections':[item['section'] for item in passages],'previous_section':previous or None}
                retrieval_output={**sections,'documents':passages}
                trace_retrieval(span,form.question,passages)
                trace_io(span,outputs=retrieval_output)
            answer_input={'question':request_info['question'],**sections,'approved':passages}
            with run.stage('answer.verify',inputs=answer_input) as span:
                if form.mode=='azure':
                    answer=structured(PolicyAnswer,'Answer only using approved policy passages. The previous section is a reference for follow-ups only. Return one exact supporting quote and section. Abstain using empty quote and section if no single passage supports the answer. Never grant exceptions.',{'question':form.question,'previous_section':previous,'approved':passages},trace_input=answer_input,summarize=lambda result:{'answer':preview(result.answer),'section':result.section if result.section in sections['sections'] else None,'quote':preview(result.quote)})
                    found=next((passage for passage in passages if passage['section']==answer.section and answer.quote.strip() and answer.quote in passage['text']),None)
                    text=answer.answer if found else None
                    quote=answer.quote if found else ''
                else:
                    terms=words(form.question)
                    matches=[(len(terms&words(item['text'])),item) for item in passages]
                    best=max((count for count,_ in matches),default=0)
                    leaders=[item for count,item in matches if count==best and best>=2]
                    found=leaders[0] if len(leaders)==1 else next((item for item in leaders if item['section']==previous),None)
                    text=found['text'] if found else None
                    quote=text or ''
                response={'answer':text or 'I couldn’t find a supported answer in the approved handbook. Ask the policy owner.','source':found,'quote':quote,'mode':form.mode,'trace':run.id,'scores':None,'score_status':'Not requested' if found else 'No verified source.'}
                answer_output={'answer':preview(response['answer']),'citation_verified':bool(found),'section':found['section'] if found else None,'quote':preview(quote) if found else None}
                trace_io(span,outputs=answer_output)
            if form.evaluate_answer and found:
                local=form.mode=='local'
                try:
                    judge_input={'question':request_info['question'],**answer_output}
                    with run.stage('ragas.deepeval.excerpt' if local else 'ragas.deepeval.judges','evaluation',judge_input) as span:
                        scores=asyncio.run(evaluate_excerpt(form.question,text,found['text']) if local else evaluate(form.question,text,[found['text']],trace_input=judge_input))
                        for name in ('ragas','deepeval','score','rubric'):span.set_attribute('evaluation.'+name,scores[name])
                        trace_io(span,outputs=score_summary(scores))
                        response.update(scores=scores,score_status='Evaluated')
                except Exception:response['score_status']='Evaluation unavailable.'
            trace_io(run.root,outputs={**answer_output,'score_status':response['score_status'],'scores':score_summary(response['scores'])})
        return {**response,**run.receipt()}

    def inspect_postgresql(connection:PostgreSQLConnection):
        url=URL.create('postgresql+psycopg',username=connection.username,password=connection.password.get_secret_value(),
                       host=connection.host,port=connection.port,database=connection.database)
        engine=create_engine(url,poolclass=NullPool,connect_args={'connect_timeout':5,'sslmode':connection.sslmode,
                             'options':'-c statement_timeout=10000'})
        try:
            with engine.connect() as db:
                db.execute(text('SET TRANSACTION READ ONLY'))
                inspector=inspect(db)
                tables=inspector.get_table_names(schema=connection.schema_name)
                rows=[]
                for table_name in tables:
                    for column in inspector.get_columns(table_name,schema=connection.schema_name):
                        rows.append({'table_name':table_name,'column_name':column['name'],'data_type':str(column['type'])})
                        if len(rows)>100:
                            raise HTTPException(422,'This schema has more than 100 fields. Choose a smaller schema for this demo scan.')
                if not rows:raise HTTPException(422,'No table columns were found in the selected PostgreSQL schema.')
                return rows
        except HTTPException:raise
        except SQLAlchemyError:
            raise HTTPException(422,'PostgreSQL connection failed. Check the host, port, database, username, password, SSL mode, and schema.') from None
        finally:
            engine.dispose()

    @router.post('/discovery')
    def discovery(connection:PostgreSQLConnection,user=Depends(officer)):
        request_info={'database_type':'postgresql','schema':connection.schema_name,'inspect':'column names and types only','agent':'azure-schema-classifier-v1'}
        with track('schema-discovery',user,request_info) as run:
            if not azure_ready():raise HTTPException(503,'The Azure schema-classification agent is not configured.')
            run.root.set_attribute('agent.mode','azure-schema-classifier')
            with run.stage('read.schema_only',inputs=request_info) as span:
                rows=inspect_postgresql(connection)
                columns={'field_count':len(rows),'columns':[{'name':item['table_name']+'.'+item['column_name'],'type':item['data_type']} for item in rows[:20]]}
                trace_io(span,outputs=columns)
            classifier_input={'database_type':'postgresql','schema':connection.schema_name,'fields':rows}
            with run.stage('agent.classify_schema','agent',classifier_input) as span:
                result=structured(SchemaClassification,
                    'You are a privacy schema-triage agent. Classify only from each supplied table name, column name, and SQL data type; never assume row contents. '
                    'Use Contact information for fields that directly name contact channels, Possible identifier for fields that may link to a person, '
                    'No schema signal when the metadata alone provides no personal-data signal, and Unclear when the metadata is insufficient. '
                    'Return every supplied field exactly once, invent no fields, and give one concise metadata-grounded reason. These are review signals, not legal classifications.',
                    classifier_input,trace_input=classifier_input,
                    summarize=lambda output:{'fields':[{'field':item.table_name+'.'+item.column_name,'signal':item.signal,'reason':preview(item.reason)} for item in output.fields]})
                expected={(item['table_name'],item['column_name']) for item in rows}
                decisions={(item.table_name,item.column_name) for item in result.fields}
                if decisions!=expected or len(result.fields)!=len(expected):
                    raise HTTPException(502,'The schema agent did not classify every supplied field exactly once.')
                fields=[item.model_dump() for item in result.fields]
                flagged=[item['table_name']+'.'+item['column_name'] for item in fields if item['signal'] not in ('No schema signal','Unclear')]
                signals={'field_count':len(fields),'flagged_count':len(flagged),'flagged_fields':flagged[:20],
                         'unclear_count':sum(item['signal']=='Unclear' for item in fields),'fields':fields}
                trace_io(span,outputs=signals)
            with run.stage('schema.agent_run_metrics','evaluation',signals) as span:
                total=len(rows)
                metrics={'coverage':len(fields)/total if total else 1.0,
                         'schema_adherence':float({(item['table_name'],item['column_name']) for item in fields}==expected),
                         'explanation_coverage':sum(bool(item['reason'].strip()) for item in fields)/total if total else 1.0,
                         'flag_rate':len(flagged)/total if total else 0.0,
                         'abstention_rate':signals['unclear_count']/total if total else 0.0,
                         'classified_fields':len(fields),'total_fields':total}
                geval=asyncio.run(evaluate_schema_classification(rows,fields,trace_input={'field_count':total,'flagged_count':len(flagged),'rubric':'schema-geval-v1'}))
                trace_io(span,outputs={**metrics,'deepeval_geval':{**geval,'score':round(geval['score'],6)}})
                for name,value in metrics.items():
                    if isinstance(value,(int,float)):span.set_attribute('evaluation.'+name,value)
                span.set_attribute('evaluation.deepeval.geval',geval['score'])
                run.root.set_attribute('schema.fields',total);run.root.set_attribute('schema.flagged',len(flagged))
            with connect() as db:db.execute('INSERT INTO scan_summaries(schema_name,flagged) VALUES (%s,%s)',(connection.schema_name,len(flagged)))
            trace_io(run.root,outputs={**signals,'metrics':metrics,'deepeval_geval':{**geval,'score':round(geval['score'],6)}})
            return {'fields':fields,**run.receipt(),'metrics':metrics,'geval':geval,'schema':connection.schema_name,'mode':'Azure schema agent · PostgreSQL names and types only'}

    @router.post('/discovery/demo')
    def demo_discovery(user=Depends(officer)):
        configured=make_url(os.environ['DATABASE_URL'])
        connection=PostgreSQLConnection(host=configured.host or 'db',port=configured.port or 5432,
            database=configured.database or 'review',username=configured.username or 'postgres',
            password=configured.password or '',schema_name='sample_claims',sslmode='disable')
        return discovery(connection,user)

    app.include_router(router)
