import asyncio
import json
import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("mcp")
from integrations.mcp_server import create_server, CompassAPI, validate_api_url
from app.main import app
from app.workspace import require_ai_ready
from test_personal_workspace import profile


class TestAPI:
    __test__ = False
    def __init__(self, client): self.client = client
    def call(self, method, path, data=None, params=None, text=False):
        r = self.client.request(method, path, json=data, params=params)
        if not r.is_success:
            raise ValueError(str(r.json()))
        return r.text if text else r.json()


def tool(server, name, **arguments):
    result = asyncio.run(server.call_tool(name, arguments))
    if isinstance(result, tuple):
        result = result[0]
    payload = json.loads(result[0].text)
    return payload['result'] if isinstance(payload, dict) and set(payload) == {'result'} else payload


def test_agent_connect_without_local_model_then_grounded_prepare(client, monkeypatch):
    profile(client)
    app.dependency_overrides.pop(require_ai_ready, None)
    assert client.get('/api/resume').status_code == 428
    server = create_server(TestAPI(client))
    def no_model(*a, **kw): pytest.fail('External agent must not call a local/cloud inference provider')
    monkeypatch.setattr('app.tailoring.ask_personal_ai', no_model)
    assert tool(server, 'connect_workspace', client='codex')['ai_ready'] is True
    w = tool(server, 'get_workspace')
    assert w['ai_provider'] == 'external_agent' and w['agent_client'] == 'codex'
    assert not w['automatic_enabled'] and 'avatar' not in w
    ctx = tool(server, 'get_tailoring_context', job_id=1)
    selection = {'skills':[0], 'projects':[0], 'experience':[], 'certifications':[]}
    preview = tool(server, 'preview_resume', job_id=1, context_hash=ctx['context_hash'], selection=selection)
    assert preview['method'] == 'personal_agent'
    assert preview['resume']['skills'] == ['React']
    result = tool(server, 'prepare_application', job_id=1, context_hash=ctx['context_hash'], selection=selection)
    assert result['outcomes']['prepared'] == 1
    assert tool(server, 'list_applications')['items'][0]['status'] == 'prepared'
    assert client.post('/api/autopilot/run',json={'mode':'prepare','job_id':1}).status_code in (200,422)
    assert tool(server, 'disconnect_workspace')['connected'] is False
    assert client.get('/api/resume').status_code == 428


def test_agent_readiness_cannot_be_saved_or_reused_after_expiry_and_mode_change(client):
    from app.workspace import ai_verification
    app.dependency_overrides.pop(require_ai_ready, None)
    client.put('/api/workspace',json={'ai_provider':'external_agent','ai_ready':True})
    assert client.get('/api/resume').status_code == 428
    assert client.post('/api/workspace/agent-connect',json={'client':'claude-code'}).status_code == 200
    assert client.get('/api/resume').status_code == 200
    client.put('/api/workspace',json={'ai_provider':'external_agent','career_goals':'Python internships'})
    assert client.get('/api/resume').status_code == 200
    assert client.put('/api/workspace',json={'ai_provider':'external_agent','automatic_enabled':True}).status_code == 422
    ai_verification['expires'] = 0
    assert client.get('/api/resume').status_code == 428
    client.post('/api/workspace/agent-connect',json={'client':'claude-code'})
    client.put('/api/workspace',json={'ai_provider':'compatible','ai_model':'local-text'})
    assert client.get('/api/resume').status_code == 428


def test_agent_rejects_stale_and_invalid_indices_and_unconfirmed_submission(client):
    profile(client)
    app.dependency_overrides.pop(require_ai_ready, None)
    server = create_server(TestAPI(client))
    tool(server,'connect_workspace',client='claude-code')
    ctx = tool(server,'get_tailoring_context',job_id=1)
    selection = {'skills':[0], 'projects':[], 'experience':[], 'certifications':[]}
    assert client.post('/api/jobs/1/tailor',json={'context_hash':'stale','selection':selection}).status_code == 422
    selection['skills'] = [999]
    assert client.post('/api/jobs/1/tailor',json={'context_hash':ctx['context_hash'],'selection':selection}).status_code == 422
    with pytest.raises(Exception, match='confirmation'):
        tool(server,'submit_prepared_application',job_id=1,confirm_submission=False)
    with pytest.raises(Exception, match='prepared draft'):
        tool(server,'submit_prepared_application',job_id=1,confirm_submission=True)
    with pytest.raises(Exception, match='receipt'):
        tool(server,'record_submission_receipt',submission_id=1,reference='',evidence='')


@pytest.mark.parametrize('url',['https://example.com','http://127.0.0.1.evil.test:8000','http://user:pw@localhost:8000','http://localhost:8000/path','http://localhost:8000?x=y'])
def test_bridge_refuses_nonlocal_destinations(url):
    with pytest.raises(ValueError): validate_api_url(url)


def test_plugin_builder_paths_with_spaces_and_both_hosts(tmp_path):
    script = Path(__file__).resolve().parents[2]/'scripts/build_agent_plugin.py'
    spec = importlib.util.spec_from_file_location('plugin_builder',script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    dest = tmp_path/'output with spaces'
    plugin = module.build(dest)
    config = json.loads((plugin/'.mcp.json').read_text())['mcpServers']['campus-compass']
    assert Path(config['command']).is_file() and Path(config['args'][0]).is_file()
    assert (plugin/'.codex-plugin/plugin.json').is_file()
    assert (plugin/'.claude-plugin/plugin.json').is_file()
    assert (plugin/'skills/campus-compass/SKILL.md').is_file()
    with pytest.raises(FileExistsError): module.build(dest)
