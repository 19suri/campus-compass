"""Release regressions: real workflow with isolated data and controlled transports."""
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Event, Thread

import httpx
import pytest

from app.models import Job
from test_personal_workspace import profile, prefs, database


@pytest.mark.parametrize('token', ['', 'user-owned-token'])
def test_real_http_connector_with_optional_authentication(client, monkeypatch, token):
    """Exercise HTTP header serialization; a mocked post hides empty-Bearer failures."""
    profile(client)
    before = client.get('/api/resume').json()
    received = []

    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            received.append((dict(self.headers), json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
            body = b'{"submitted":true,"reference":"  LOCAL-TEST-ONLY  "}'
            self.send_response(200)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Receiver)
    thread = Thread(target=lambda: server.serve_forever(poll_interval=0.05), daemon=True)
    thread.start()
    monkeypatch.setattr('app.settings.settings.submission_url', f'http://127.0.0.1:{server.server_port}/apply')
    monkeypatch.setattr('app.settings.settings.submission_token', token)
    try:
        run = client.post('/api/autopilot/run', json={'mode': 'live', 'job_id': 1}).json()
        assert run['outcomes']['submitted'] == 1
        assert len(received) == 1
        headers, payload = received[0]
        assert headers.get('Authorization') == (f'Bearer {token}' if token else None)
        assert headers['Idempotency-Key'].startswith('application-')
        assert 'source_resume' not in payload
        assert payload['resume']['skills'] == ['React', 'JavaScript']
        assert len(payload['resume']['projects']) == 1
        assert client.get('/api/submissions').json()[0]['payload']['reference'] == 'LOCAL-TEST-ONLY'
        assert client.post('/api/autopilot/run', json={'mode': 'live', 'job_id': 1}).json()['created'] == 0
        assert len(received) == 1
        assert client.get('/api/resume').json() == before
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


@pytest.mark.parametrize('status', ['applied', 'interview', 'withdrawn'])
def test_autopilot_and_agent_skip_manually_applied_jobs(client, monkeypatch, status):
    profile(client)
    client.post('/api/jobs/1/applications', json={'status': status})
    monkeypatch.setattr('app.settings.settings.submission_url', 'https://connector.example/apply')
    def unexpected(*args, **kwargs): raise AssertionError('Previously applied job must never contact a connector/model again')
    monkeypatch.setattr('app.autopilot.httpx.post', unexpected)
    assert client.post('/api/autopilot/run', json={'mode':'live', 'job_id':1}).json()['created'] == 0
    assert client.post('/api/autopilot/run', json={'mode':'prepare','job_id':1}).json()['created'] == 0
    assert 1 not in [t['job_id'] for t in client.get('/api/agent/tasks').json()['tasks']]
    assert client.get('/api/submissions').json() == []


def test_whitespace_receipt_is_not_a_confirmed_submission(client, monkeypatch):
    profile(client)
    monkeypatch.setattr('app.settings.settings.submission_url', 'https://connector.example/apply')
    monkeypatch.setattr('app.autopilot.httpx.post', lambda url, **kw:
        httpx.Response(200, json={'submitted':True,'reference':'   '}, request=httpx.Request('POST',url)))
    run = client.post('/api/autopilot/run', json={'mode':'live','job_id':1}).json()
    assert run['outcomes']['submitted'] == 0
    assert run['outcomes']['needs_review'] == 1
    assert client.get('/api/submissions').json()[0]['status'] == 'needs_review'
    assert client.post('/api/autopilot/run',json={'mode':'live','job_id':1}).json()['created'] == 0


@pytest.mark.parametrize('token', ['', 'user-owned-token'])
def test_status_connector_only_sends_authorization_when_configured(client, monkeypatch, token):
    profile(client)
    client.post('/api/autopilot/run', json={'mode': 'prepare', 'job_id': 1})
    row = client.get('/api/submissions').json()[0]
    client.post(f"/api/submissions/{row['id']}/record-receipt",
                json={'submitted': True, 'reference': 'LOCAL-TEST-ONLY'})
    monkeypatch.setattr('app.settings.settings.submission_status_url', 'https://connector.example/status')
    monkeypatch.setattr('app.settings.settings.submission_token', token)

    def status(url, **kwargs):
        assert kwargs['headers'].get('Authorization') == (f'Bearer {token}' if token else None)
        return httpx.Response(200, json={'updates': [{'submission_id': row['id'], 'status': 'interview'}]},
                              request=httpx.Request('POST', url))

    monkeypatch.setattr('app.application_tracking.httpx.post', status)
    assert client.post('/api/submissions/sync-status').json() == {'updated': 1}
    assert client.get('/api/application-dashboard').json()[0]['status'] == 'interview'


def test_closed_and_expired_jobs_explain_why_autopilot_cannot_run(client):
    profile(client)
    with database() as db:
        db.get(Job,1).state='closed'
        db.commit()
    r=client.post('/api/autopilot/run',json={'mode':'prepare','job_id':1})
    assert r.status_code == 422 and 'closed' in r.json()['detail'].lower()
    with database() as db:
        db.get(Job,1).state='active'
        db.get(Job,1).deadline=date.today()-timedelta(days=1)
        db.commit()
    r=client.post('/api/autopilot/run',json={'mode':'prepare','job_id':1})
    assert r.status_code == 422 and 'Deadline passed' in r.json()['detail']
    assert client.get('/api/submissions').json() == []


def test_hourly_worker_prepares_real_workflow_and_respects_batch_limit(client, monkeypatch):
    from app.job_worker import refresh_loop
    from app.autopilot import process_applications
    profile(client)
    before=client.get('/api/resume').json()
    with database() as db:
        first,second=db.get(Job,1),db.get(Job,3)
        second.title,second.description=first.title,first.description
        second.is_fictional=False
        db.commit()
    monkeypatch.setattr('app.workspace.ai_ready',lambda p:True)
    prefs(client,ai_provider='compatible',ai_model='test-local',automatic_enabled=True,automatic_mode='prepare',batch_limit=1)
    stop=Event()
    monkeypatch.setattr('app.job_worker.SessionLocal',database)
    monkeypatch.setattr('app.job_worker.sync_feeds',lambda db:None)
    model_calls=[]
    def model(url,**kwargs):
        assert url.endswith('/chat/completions')
        model_calls.append(url)
        return httpx.Response(200,json={'choices':[{'message':{'content':'{"skills":[0],"projects":[0],"experience":[],"certifications":[]}'}}]},request=httpx.Request('POST',url))
    monkeypatch.setattr('app.tailoring.httpx.post',model)
    def once(data,db):
        try:
            assert process_applications(data,db)['outcomes']['prepared']==1
        finally:stop.set()
    monkeypatch.setattr('app.autopilot.process_applications',once)
    refresh_loop(stop)
    rows=client.get('/api/submissions').json()
    assert len(rows)==1 and rows[0]['status']=='prepared'
    assert len(model_calls)==1
    assert client.get('/api/resume').json()==before
