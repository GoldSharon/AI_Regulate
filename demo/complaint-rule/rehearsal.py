import json
import os
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Literal

import httpx
import psycopg
from fastapi import FastAPI
from fastapi.responses import FileResponse
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

import intake


ROOT = Path(__file__).resolve().parent
CASE = json.loads((ROOT / 'case.json').read_text())
stage = ContextVar('rehearsal_stage', default='before')
controls = {item['id']: item for item in CASE['controls']}


@contextmanager
def fixture_connection():
    with psycopg.connect(os.environ['DATABASE_URL'], row_factory=dict_row, options='-c search_path=pg_temp') as db:
        db.execute('CREATE TEMP TABLE control_assets(id text, policy text, system_name text, owner_id text, content jsonb)')
        db.execute('CREATE TEMP TABLE run_log(id text, agent text, actor text, steps jsonb, export_requested boolean)')
        for item in CASE['sections']:
            version = 'v2' if stage.get() == 'published' and 'v2' in item else 'v1'
            control = controls[item['control']]
            db.execute('INSERT INTO control_assets VALUES (%s,%s,%s,%s,%s)', (control['id'], f"{item['id']} · {version}", control['system'], control['owner'], Jsonb({'policy_status': 'approved', 'policy_text': item[version]})))
        yield db


qa_router = FastAPI()
intake.install(qa_router, fixture_connection, lambda: 'rehearsal', None, None)
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


class RehearsalQuestion(BaseModel):
    stage: Literal['before', 'review', 'published']
    question: str = Field(min_length=3, max_length=800)


@app.post('/ask')
async def ask(form: RehearsalQuestion):
    token = stage.set(form.stage)
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=qa_router), base_url='http://rehearsal') as client:
            response = await client.post('/api/policy-qa', json={'question':form.question,'mode':'local','evaluate_answer':False})
        response.raise_for_status()
        result = response.json()
        return {'answer': result['answer'], 'section': (result['source'] or {}).get('section'), 'quote': result['quote']}
    finally:
        stage.reset(token)


@app.get('/')
def home():
    return FileResponse(ROOT / 'generated' / 'start-here.html', media_type='text/html')
