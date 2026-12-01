from contextlib import contextmanager
from unittest.mock import patch
from uuid import uuid4
from fastapi.testclient import TestClient
import service

with service.connect() as connection:
    with connection.transaction(force_rollback=True):
        @contextmanager
        def checkout():
            yield connection

        with patch.object(service,'connect',checkout):
            client=TestClient(service.app)
            for channel in ('desk','email_button'):
                for choice in ('approve','reject'):
                    finding='CHECK-'+uuid4().hex
                    service.publish_draft(connection,(finding,'Test §1','Test clause','Test control','Test evidence','Test interpretation','Test action','medium','Test timing','ops'),'RBI')
                    form=dict(revision=1,decision=choice,owner='ops',action='Test action',summary='Test interpretation',channel=channel,note='')
                    endpoint='/api/findings/'+finding+'/review'
                    service.app.dependency_overrides[service.identity]=lambda:'officer'
                    assert client.post(endpoint,json=form).status_code==403
                    service.app.dependency_overrides[service.identity]=lambda:'rbi_officer'
                    assert client.post(endpoint,json={**form,'note':'   '}).status_code==422
                    assert connection.execute('SELECT state FROM findings WHERE id=%s',(finding,)).fetchone()['state']=='pending'
                    form['note']='Verified the cited clause for '+choice
                    result=client.post(endpoint,json=form);assert result.status_code==200,result.text
                    assert result.json()=={'state':{'approve':'approved','reject':'rejected'}[choice],'revision':2}
                    assert client.post(endpoint,json=form).status_code==409
                    event=connection.execute('SELECT actor,detail FROM events WHERE finding_id=%s AND kind=%s',(finding,'review '+choice)).fetchone()
                    assert event['actor']=='rbi_officer' and event['detail']['note']==form['note'] and event['detail']['channel']==channel
                    tasks=connection.execute('SELECT count(*) AS total FROM tasks WHERE finding_id=%s',(finding,)).fetchone()['total'];assert tasks==(choice=='approve')
                    print(channel,choice,'OK (comments, authorization, outcome, audit, replay and assignment)')
            service.app.dependency_overrides.clear()
print('Temporary findings, decisions, emails and tasks rolled back.')
