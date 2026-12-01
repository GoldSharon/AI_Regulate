import json
import sys
from contextlib import contextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

import intake
import service
from analysis_engine import convert_pdf, markdown_clauses, pages_to_markdown


fixture = Path(sys.argv[1])
case = json.loads((fixture / 'case.json').read_text())
actor = 'officer'
with service.connect() as db, db.transaction(force_rollback=True):
    for table in ('sources','findings','tasks','events','outbox','finding_controls','run_log'):
        db.execute(f'CREATE TEMP TABLE {table} (LIKE public.{table} INCLUDING ALL)')

    @contextmanager
    def checkout():
        yield db

    application = FastAPI()
    intake.install(application,checkout,lambda:actor,service.publish_draft,service.audit)
    client = TestClient(application)
    baseline = None
    for document in case['circulars']:
        actor = 'officer'
        raw = (fixture / 'generated' / document['file']).read_bytes()
        params = {'title':document['title'],'department':'RBI','mode':'local'}
        if document['id']=='SIM-PAY-02':params['previous']=baseline
        result = client.post('/api/sources/upload', params=params, content=raw)
        assert result.status_code==200,result.text
        data=result.json();source=data['source']
        assert not data['duplicate'] and len(data['findings'])==len(document['clauses'])
        if baseline is None:baseline=source
        pages,markdown,chunks=convert_pdf(raw)
        assert db.execute('SELECT markdown FROM sources WHERE id=%s',(source,)).fetchone()['markdown']==markdown
        rows=db.execute('SELECT state,quote,analysis FROM findings WHERE source_id=%s',(source,)).fetchall()
        for expected in document['clauses']:
            assert any(row['state']=='pending' and row['analysis']['ref']=='§'+expected['ref'] and expected['text'] in row['quote'] and row['analysis']['checks']['source_quote'] for row in rows)
        if 'previous' in params:assert rows[0]['analysis']['previous_quote']
        response=client.post('/api/sources/upload',params=params,content=raw);assert response.json()['duplicate']
        for actor,expected in [('rbi_officer',200),('sebi_officer',404),('ops',404)]:
            for extension in ('pdf','markdown'):
                asset=client.get(f'/api/sources/{source}/{extension}');assert asset.status_code==expected
                if expected==200:assert asset.content==(raw if extension=='pdf' else markdown.encode())
        actor='officer';db.execute('UPDATE sources SET markdown=NULL WHERE id=%s',(source,));assert client.get(f'/api/sources/{source}/markdown').text==markdown
        print(document['id'],len(rows),'pending findings; citations, deduplication, scoped downloads and legacy transcript OK')
    result=client.post('/api/sources/upload',params={'department':'RBI'},content=b'not a PDF');assert result.status_code==422
    pages=[{'page':number,'clauses':[{'page':number,'ref':'§1','text':'### ## Page 2 `<literal>` & costs'}]} for number in range(1,3)]
    assert markdown_clauses(pages_to_markdown(pages))==[page['clauses'][0] for page in pages]
    for entry in intake.CATALOG:
        pages,_,chunks=convert_pdf(Path('data/circulars',entry+'.pdf').read_bytes());assert {chunk['page'] for chunk in chunks}=={page['page'] for page in pages}
print('Isolated test rolled back. No workspace findings, sign-offs or email created.')
