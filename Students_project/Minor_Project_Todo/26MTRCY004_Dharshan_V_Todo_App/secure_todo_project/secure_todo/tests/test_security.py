import tempfile
import os
import pytest
from app import create_app

@pytest.fixture()
def client():
    fd, path = tempfile.mkstemp()
    os.close(fd)
    app = create_app({
        "TESTING": True,
        "WTF_CSRF_ENABLED": False,
        "DATABASE": path,
        "SECRET_KEY": "test-secret-key-that-is-long-enough",
        "RATELIMIT_ENABLED": False,
    })
    with app.test_client() as client:
        yield client
    os.unlink(path)

def register(client, username, password="correct-horse-battery"):
    return client.post("/register", data={"username": username, "password": password}, follow_redirects=True)

def test_security_headers(client):
    response = client.get("/login")
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"

def test_user_cannot_view_other_users_tasks(client):
    register(client, "alice")
    client.post("/todos", data={"title": "Alice private task", "description": ""})
    client.post("/logout")
    register(client, "bob")
    response = client.get("/")
    assert b"Alice private task" not in response.data

def test_login_required(client):
    client.post("/logout")
    response = client.post("/todos", data={"title": "Nope"})
    assert response.status_code == 401
