import httpx
import pytest
from fastapi.testclient import TestClient
import educosys_claude.web.app as web
from test_retrieval import archive


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv('GROQ_API_KEY', raising=False)
    monkeypatch.delenv('DEMO_ACCESS_CODE', raising=False)
    web.traffic.clear()
    web.indexes.clear()
    web.inflight.clear()
    web.usage.update(total=0, sessions={})
    with TestClient(web.app) as handle:
        handle.get('/api/session')
        yield handle


def test_home_health_and_source(client):
    assert client.get('/').status_code == 200
    assert client.get('/health').json()['sample_chunks'] >= 3
    response = client.get('/api/session')
    assert response.json()['ai_connected'] is False
    assert 'inventory.py' in response.json()['files']
    assert client.get('/api/source', params={'path':'../../.env'}).status_code == 404
    assert "script-src 'self'" in response.headers['content-security-policy']


def test_source_search_without_ai_key(client):
    result = client.post('/api/ask', json={'question':'How is inventory stock reserved?'}).json()
    assert result['mode'] == 'source'
    assert result['citations'][0]['source'] == 'inventory.py'
    assert 'no AI answer generated' in result['answer']


def test_no_evidence_abstains(client):
    result = client.post('/api/ask', json={'question':'galaxy unicorn spaceship'}).json()
    assert result['citations'] == []
    assert "couldn't find supporting code" in result['answer']


def test_uploaded_projects_are_isolated(client):
    response = client.post('/api/upload', files={'file':('project.zip', archive({'private.py':'def hidden_feature():\n    return 42'}))})
    assert response.status_code == 200
    assert client.get('/api/session').json()['files'] == ['private.py']
    with TestClient(web.app) as stranger:
        assert 'private.py' not in stranger.get('/api/session').json()['files']
        assert stranger.get('/api/source', params={'path':'private.py'}).status_code == 404
    assert client.post('/api/reset', json={}).status_code == 200
    assert 'inventory.py' in client.get('/api/session').json()['files']


def test_cross_origin_and_oversized_requests_rejected(client):
    assert client.post('/api/ask', json={'question':'stock'}, headers={'Origin':'https://evil.example'}).status_code == 403
    assert client.post('/api/ask', content='x' * 20000).status_code == 413


def test_canonical_render_https_origin_allowed(client, monkeypatch):
    monkeypatch.setenv('RENDER_EXTERNAL_URL', 'https://codepilot.example')
    assert client.post('/api/ask', json={'question':'inventory stock'}, headers={'Origin':'https://codepilot.example'}).status_code == 200


def test_secret_not_exposed_and_code_required(client, monkeypatch):
    monkeypatch.setenv('GROQ_API_KEY', 'test-secret-do-not-leak')
    monkeypatch.setenv('DEMO_ACCESS_CODE', 'code-secret')
    response = client.post('/api/ask', json={'question':'inventory stock'})
    assert response.status_code == 403
    assert 'test-secret' not in client.get('/api/session').text
    assert 'code-secret' not in client.get('/api/session').text


def test_ai_response_and_history_with_mock_transport(client, monkeypatch):
    monkeypatch.setenv('GROQ_API_KEY', 'test-secret')
    real_client = httpx.AsyncClient
    def mock_request(request):
        assert request.url.host == 'api.groq.com'
        assert 'inventory.py' in request.content.decode()
        return httpx.Response(200, json={'choices':[{'message':{'content':'A lock protects stock updates [inventory.py:5-19].'}}]})
    monkeypatch.setattr(web.httpx, 'AsyncClient', lambda **kw: real_client(transport=httpx.MockTransport(mock_request), **kw))
    response = client.post('/api/ask', json={'question':'How is inventory stock protected?'})
    assert response.status_code == 200
    assert response.json()['mode'] == 'ai'
    assert len(client.get('/api/session').json()['history']) == 2
    assert not web.inflight


def test_daily_quota_stops_calls(client, monkeypatch):
    monkeypatch.setenv('GROQ_API_KEY', 'test-secret')
    monkeypatch.setenv('DEMO_DAILY_CALL_LIMIT', '0')
    assert client.post('/api/ask', json={'question':'inventory stock'}).status_code == 429
    assert client.post('/api/ask', json={'question':'inventory stock', 'source_only':True}).status_code == 200


@pytest.mark.parametrize('status,payload', [(401, {'error':'bad credentials'}), (429, {'error':'rate limit'}), (200, {'choices':[]})])
def test_upstream_failures_are_safe_and_release_request(client, monkeypatch, status, payload):
    monkeypatch.setenv('GROQ_API_KEY', 'test-secret')
    real_client = httpx.AsyncClient
    monkeypatch.setattr(web.httpx, 'AsyncClient', lambda **kw: real_client(transport=httpx.MockTransport(lambda request: httpx.Response(status, json=payload)), **kw))
    response = client.post('/api/ask', json={'question':'inventory stock'})
    assert response.status_code == (429 if status == 429 else 502)
    assert 'bad credentials' not in response.text
    assert 'test-secret' not in response.text
    assert not web.inflight
