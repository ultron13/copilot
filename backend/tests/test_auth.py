import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.fixture()
def client():
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c


@pytest.fixture()
def auth_client(client):
    client.post("/api/auth/login", json={"username": "user", "password": "password"})
    return client


def test_login_valid_credentials(client):
    response = client.post("/api/auth/login", json={"username": "user", "password": "password"})
    assert response.status_code == 200
    assert response.json() == {"username": "user"}
    assert "auth_token" in client.cookies


def test_login_invalid_credentials(client):
    response = client.post("/api/auth/login", json={"username": "user", "password": "wrong"})
    assert response.status_code == 401


def test_login_unknown_user(client):
    response = client.post("/api/auth/login", json={"username": "nobody", "password": "x"})
    assert response.status_code == 401


def test_me_with_valid_cookie(auth_client):
    response = auth_client.get("/api/auth/me")
    assert response.status_code == 200
    assert response.json() == {"username": "user"}


def test_me_without_cookie(client):
    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_me_with_invalid_token(client):
    client.cookies.set("auth_token", "not-a-real-token")
    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_logout_clears_cookie(auth_client):
    assert "auth_token" in auth_client.cookies
    response = auth_client.post("/api/auth/logout")
    assert response.status_code == 200
    assert auth_client.cookies.get("auth_token") in (None, "")
