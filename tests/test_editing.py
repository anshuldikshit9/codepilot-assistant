import io
import json
import zipfile

import httpx
import pytest
from fastapi.testclient import TestClient

import educosys_claude.web.app as web
from educosys_claude.web.editing import Workspace, read_repository, safe_path
from test_retrieval import archive
from test_web import client


def proposal(path='app.py', content='value = 2\n'):
    return {'summary': 'Update value', 'changes': [{'path': path, 'content': content}]}


def mock_model(monkeypatch, result):
    monkeypatch.setenv('GROQ_API_KEY', 'test-key')
    real = httpx.AsyncClient
    def respond(request):
        body = json.loads(request.content)
        assert body['response_format']['type'] == 'json_object'
        assert 'complete_files' in body['messages'][-1]['content']
        return httpx.Response(200, json={'choices': [{'message': {'content': json.dumps(result)}}]})
    monkeypatch.setattr(web.httpx, 'AsyncClient', lambda **kw: real(transport=httpx.MockTransport(respond), **kw))


def test_local_accept_reject_create_delete_and_preserve_line_endings(tmp_path):
    file = tmp_path / 'app.py'
    file.write_bytes(b'value = 1\r\n')
    ws = read_repository(str(tmp_path))
    p = ws.propose(proposal(), {'app.py'})
    assert file.read_bytes() == b'value = 1\r\n'
    assert 'before' not in p['changes'][0]
    ws.decide(p['id'], 'app.py', 'reject')
    assert file.read_bytes() == b'value = 1\r\n'
    p = ws.propose(proposal(), {'app.py'})
    ws.decide(p['id'], 'app.py', 'accept')
    assert file.read_bytes() == b'value = 2\r\n'
    with pytest.raises(ValueError, match='already'):
        ws.decide(p['id'], 'app.py', 'accept')
    p = ws.propose(proposal('tests/test_new.py', 'assert True\n'), set())
    ws.decide(p['id'], 'tests/test_new.py', 'accept')
    assert (tmp_path / 'tests/test_new.py').exists()
    p = ws.propose(proposal('app.py', None), {'app.py'})
    ws.decide(p['id'], 'app.py', 'accept')
    assert not file.exists()


def test_external_modifications_are_never_overwritten(tmp_path):
    file = tmp_path / 'app.py'
    file.write_text('value = 1\n')
    ws = read_repository(str(tmp_path))
    p = ws.propose(proposal(), {'app.py'})
    file.write_text('value = 999\n')
    with pytest.raises(ValueError, match='changed on disk'):
        ws.decide(p['id'], 'app.py', 'accept')
    assert file.read_text() == 'value = 999\n'
    assert ws.proposal['changes'][0]['status'] == 'pending'


def test_new_file_collision_is_not_overwritten(tmp_path):
    (tmp_path / 'app.py').write_text('pass\n')
    ws = read_repository(str(tmp_path))
    p = ws.propose(proposal('new.py'), set())
    (tmp_path / 'new.py').write_text('user_work = True\n')
    with pytest.raises(ValueError, match='changed on disk'):
        ws.decide(p['id'], 'new.py', 'accept')


@pytest.mark.parametrize('path', ['../app.py', '/tmp/app.py', 'C:/app.py', '.git/config.py',
    'node_modules/a.js', 'a/../../b.py', 'a\\b.py', '.env', 'x.json', 'CON.py', 'folder./a.py'])
def test_unsafe_paths_are_rejected(path):
    with pytest.raises(ValueError):
        safe_path(path)


def test_invalid_and_unread_proposals_rejected():
    ws = Workspace({'app.py': 'value = 1\n'})
    with pytest.raises(ValueError, match='had not read'):
        ws.propose(proposal(), set())
    with pytest.raises(ValueError, match='syntax'):
        ws.propose(proposal(content='def broken(:'), {'app.py'})
    with pytest.raises(ValueError, match='Duplicate'):
        ws.propose({'summary': 'x', 'changes': [proposal()['changes'][0]] * 2}, {'app.py'})
    assert ws.proposal is None


def test_repository_ignores_secrets_and_dependencies(tmp_path):
    (tmp_path / 'app.py').write_text('pass\n')
    (tmp_path / '.env').write_text('SECRET=abc')
    (tmp_path / 'config.json').write_text('{}')
    (tmp_path / 'node_modules').mkdir()
    (tmp_path / 'node_modules/x.js').write_text('secret')
    assert set(read_repository(str(tmp_path)).documents) == {'app.py'}


def test_symlink_swap_rejected(tmp_path):
    file = tmp_path / 'app.py'
    file.write_text('value = 1\n')
    ws = read_repository(str(tmp_path))
    p = ws.propose(proposal(), {'app.py'})
    other = tmp_path / 'other.py'
    other.write_text('value = 1\n')
    file.unlink()
    try:
        file.symlink_to(other)
    except OSError:
        pytest.skip('Creating symbolic links requires Windows developer mode or privileges')
    with pytest.raises(ValueError, match='Linked'):
        ws.decide(p['id'], 'app.py', 'accept')
    assert other.read_text() == 'value = 1\n'


def test_end_to_end_proposal_review_refresh_export(client, monkeypatch):
    client.post('/api/upload', files={'file': ('repo.zip', archive({'app.py': 'value = 1\n', 'style.css': 'body {}'}))})
    mock_model(monkeypatch, proposal())
    response = client.post('/api/changes', json={'question': 'Change value to 2'})
    assert response.status_code == 200, response.text
    p = response.json()['proposal']
    assert client.get('/api/source', params={'path': 'app.py'}).json()['content'] == 'value = 1\n'
    assert client.get('/api/session').json()['proposal']['id'] == p['id']
    assert client.post('/api/changes', json={'question': 'Change it again'}).status_code == 409
    decision = {'proposal_id': p['id'], 'path': 'app.py', 'decision': 'accept'}
    with TestClient(web.app) as stranger:
        assert stranger.post('/api/changes/decision', json=decision).status_code == 409
    assert client.post('/api/changes/decision', json=decision).status_code == 200
    assert client.get('/api/source', params={'path': 'app.py'}).json()['content'] == 'value = 2\n'
    assert client.post('/api/changes/decision', json=decision).status_code == 409
    with zipfile.ZipFile(io.BytesIO(client.get('/api/export').content)) as zipped:
        assert zipped.read('app.py') == b'value = 2\n'
        assert zipped.read('style.css') == b'body {}'
    assert not web.inflight


def test_local_access_requires_opt_in_loopback_and_valid_host(client, monkeypatch, tmp_path):
    (tmp_path / 'app.py').write_text('pass\n')
    monkeypatch.delenv('CODEPILOT_LOCAL_EDIT', raising=False)
    assert client.post('/api/repository', json={'path': str(tmp_path)}).status_code == 403
    monkeypatch.setenv('CODEPILOT_LOCAL_EDIT', '1')
    monkeypatch.delenv('RENDER', raising=False)
    assert client.post('/api/repository', json={'path': str(tmp_path)}).status_code == 403
    with TestClient(web.app, base_url='http://127.0.0.1', client=('127.0.0.1', 50000)) as local:
        assert local.post('/api/repository', json={'path': str(tmp_path)}).status_code == 200
        session = local.get('/api/session').json()
        assert session['workspace_kind'] == 'local'
        mock_model(monkeypatch, proposal(content='answer = 42\n'))
        p = local.post('/api/changes', json={'question': 'Set answer to 42'}).json()['proposal']
        assert (tmp_path / 'app.py').read_text() == 'pass\n'
        assert local.post('/api/changes/decision', json={'proposal_id': p['id'], 'path': 'app.py', 'decision': 'accept'}).status_code == 200
        assert (tmp_path / 'app.py').read_text() == 'answer = 42\n'
    with TestClient(web.app, base_url='http://attacker.example', client=('127.0.0.1', 50000)) as rebound:
        assert rebound.post('/api/repository', json={'path': str(tmp_path)}).status_code == 403


def test_malformed_model_proposal_releases_request(client, monkeypatch):
    mock_model(monkeypatch, {'summary': 'bad', 'changes': [{'path': '../escape.py', 'content': 'pass'}]})
    assert client.post('/api/changes', json={'question': 'Make a change'}).status_code == 502
    assert not web.inflight
    assert client.get('/api/session').json()['proposal'] is None


def test_changes_need_ai_and_access_code(client, monkeypatch):
    assert client.post('/api/changes', json={'question': 'Make a change'}).status_code == 400
    monkeypatch.setenv('GROQ_API_KEY', 'test-key')
    monkeypatch.setenv('DEMO_ACCESS_CODE', 'required')
    assert client.post('/api/changes', json={'question': 'Make a change'}).status_code == 403


def test_plain_files_import_and_approved_download(client, monkeypatch):
    imported = client.post('/api/files', json={'name': 'My folder', 'files': [
        {'path':'notes.txt', 'content':'original\r\n'}, {'path':'src/app.py', 'content':'value = 1\n'}]})
    assert imported.status_code == 200
    workspace_id = imported.json()['workspace_id']
    assert client.get('/api/session').json()['project'] == 'My folder'
    mock_model(monkeypatch, proposal('notes.txt', 'updated\n'))
    result = client.post('/api/changes', json={'question':'Update the notes'}).json()
    p = result['proposal']
    query = {'workspace_id':workspace_id, 'proposal_id':p['id'], 'path':'notes.txt'}
    assert client.get('/api/changes/file', params=query).status_code == 409
    client.post('/api/changes/decision', json={'proposal_id':p['id'], 'path':'notes.txt', 'decision':'accept'})
    content = client.get('/api/changes/file', params=query)
    assert content.status_code == 200
    assert content.json()['before'] == 'original\r\n'
    assert content.json()['after'] == 'updated\r\n'
    with TestClient(web.app) as stranger:
        assert stranger.get('/api/changes/file', params=query).status_code == 409
    client.post('/api/reset', json={})
    assert client.get('/api/changes/file', params=query).status_code == 409


@pytest.mark.parametrize('files', [
    [{'path':'../outside.py','content':'pass'}],
    [{'path':'.env','content':'SECRET=x'}],
    [{'path':'node_modules/a.js','content':'x'}],
    [{'path':'a.py','content':'x'}, {'path':'A.py','content':'y'}],
    [{'path':'a.py','content':'\x00'}],
    [{'path':'a.txt','content':'é'*70000}],
    [{'path':f'{i}.txt','content':'x'*120000} for i in range(9)],
])
def test_plain_files_reject_invalid_or_oversized_content(client, files):
    assert client.post('/api/files', json={'files':files}).status_code in {400,422}
    assert 'inventory.py' in client.get('/api/session').json()['files']


def test_large_valid_import_and_cross_origin_guard(client):
    data = {'files':[{'path':'notes.txt','content':'a'*100000}]}
    assert client.post('/api/files', json=data, headers={'Origin':'https://evil.example'}).status_code == 403
    assert client.post('/api/files', json=data).status_code == 200
    assert len(client.get('/api/source', params={'path':'notes.txt'}).json()['content']) == 100000


def test_import_cannot_replace_an_inflight_workspace(client):
    sid = client.cookies.get('codepilot_session').split('.')[0]
    web.inflight.add(sid)
    assert client.post('/api/files', json={'files':[{'path':'a.txt','content':'hello'}]}).status_code == 409
    web.inflight.discard(sid)
