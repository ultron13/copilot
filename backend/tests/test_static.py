from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.main import app

STATIC_DIR = Path(__file__).parents[2] / "backend" / "static"


@pytest.fixture(autouse=True)
def index_html():
    index = STATIC_DIR / "index.html"
    index.write_text("<html><body><h1>Kanban Studio</h1></body></html>")
    yield
    index.unlink(missing_ok=True)


client = TestClient(app)


def test_root_returns_html():
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def test_root_serves_kanban_index():
    response = client.get("/")
    assert "Kanban Studio" in response.text
