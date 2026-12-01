import pytest
from app.main import app

@pytest.fixture
def client():
    app.config.update(TESTING=True)
    return app.test_client()

def test_default_route(client):
    response = client.get('/')
    assert response.status_code == 200
    assert response.get_data(as_text=True) == '<p>Hello World!</p>'

def test_health_status(client):
    response = client.get('/health')
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}

def test_get_version(monkeypatch, client):
    monkeypatch.setenv("COMMIT_SHA", "random_number")
    response = client.get('/version')
    assert response.get_json() == {"version": "random_number"}

def test_default_get_version(monkeypatch, client):
    monkeypatch.delenv("COMMIT_SHA", raising=False)
    response = client.get('/version')
    assert response.get_json() == {"version": "unknown"}