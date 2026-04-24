"""
Board API tests.  Each test gets a fresh in-memory SQLite database via the
test_db fixture.  StaticPool ensures every session shares the same connection,
so init_db() seeds are visible to subsequent requests.
"""

from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from jose import jwt
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.config import JWT_ALGORITHM, JWT_SECRET
from backend.models import Base


@pytest.fixture()
async def test_db(monkeypatch, tmp_path):
    db_file = tmp_path / "test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")

    @event.listens_for(engine.sync_engine, "connect")
    def _set_fk_pragma(dbapi_conn, _):
        dbapi_conn.execute("PRAGMA foreign_keys = ON")

    Session = async_sessionmaker(engine, expire_on_commit=False)

    import backend.database as db_mod

    monkeypatch.setattr(db_mod, "engine", engine)
    monkeypatch.setattr(db_mod, "AsyncSessionLocal", Session)

    from backend.database import get_db, init_db
    from backend.main import app

    async def override_get_db():
        async with Session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    await init_db()

    yield Session

    app.dependency_overrides.pop(get_db, None)
    await engine.dispose()


@pytest.fixture()
async def db_client(test_db):
    from backend.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        r = await ac.post("/api/auth/login", json={"username": "user", "password": "password"})
        assert r.status_code == 200
        yield ac


@pytest.fixture()
async def anon_client(test_db):
    from backend.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


def _token_for(username: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(seconds=3600)
    return jwt.encode({"sub": username, "exp": expire}, JWT_SECRET, algorithm=JWT_ALGORITHM)


# ── board read ────────────────────────────────────────────────────────────────


async def test_get_board_returns_five_columns(db_client):
    r = await db_client.get("/api/board")
    assert r.status_code == 200
    cols = r.json()["columns"]
    assert len(cols) == 5
    assert [c["title"] for c in cols] == ["Backlog", "Discovery", "In Progress", "Review", "Done"]


async def test_get_board_columns_start_empty(db_client):
    for col in (await db_client.get("/api/board")).json()["columns"]:
        assert col["cards"] == []


async def test_get_board_requires_auth(anon_client):
    assert (await anon_client.get("/api/board")).status_code == 401


async def test_get_board_unknown_user_returns_404(anon_client):
    token = _token_for("ghost")
    anon_client.cookies.set("auth_token", token)
    assert (await anon_client.get("/api/board")).status_code == 404


# ── card create ───────────────────────────────────────────────────────────────


async def test_create_card_appears_in_board(db_client):
    col_id = (await db_client.get("/api/board")).json()["columns"][0]["id"]
    r = await db_client.post(
        "/api/board/cards", json={"column_id": col_id, "title": "New card", "details": "Notes"}
    )
    assert r.status_code == 201
    card = r.json()
    assert card["title"] == "New card"
    assert card["position"] == 0
    col = next(
        c for c in (await db_client.get("/api/board")).json()["columns"] if c["id"] == col_id
    )
    assert any(c["id"] == card["id"] for c in col["cards"])


async def test_create_card_invalid_column_returns_404(db_client):
    r = await db_client.post("/api/board/cards", json={"column_id": 99999, "title": "x"})
    assert r.status_code == 404


async def test_create_card_requires_auth(anon_client):
    assert (
        await anon_client.post("/api/board/cards", json={"column_id": 1, "title": "x"})
    ).status_code == 401


# ── card update ───────────────────────────────────────────────────────────────


async def test_update_card(db_client):
    col_id = (await db_client.get("/api/board")).json()["columns"][0]["id"]
    card_id = (
        await db_client.post("/api/board/cards", json={"column_id": col_id, "title": "Old"})
    ).json()["id"]
    r = await db_client.patch(
        f"/api/board/cards/{card_id}", json={"title": "Updated", "details": "New"}
    )
    assert r.status_code == 200
    assert r.json()["title"] == "Updated"
    assert r.json()["details"] == "New"


async def test_update_nonexistent_card_returns_404(db_client):
    assert (await db_client.patch("/api/board/cards/99999", json={"title": "x"})).status_code == 404


async def test_update_card_requires_auth(anon_client):
    assert (await anon_client.patch("/api/board/cards/1", json={"title": "x"})).status_code == 401


# ── card delete ───────────────────────────────────────────────────────────────


async def test_delete_card_removes_it(db_client):
    col_id = (await db_client.get("/api/board")).json()["columns"][0]["id"]
    card_id = (
        await db_client.post("/api/board/cards", json={"column_id": col_id, "title": "Bye"})
    ).json()["id"]
    assert (await db_client.delete(f"/api/board/cards/{card_id}")).status_code == 204
    col = next(
        c for c in (await db_client.get("/api/board")).json()["columns"] if c["id"] == col_id
    )
    assert not any(c["id"] == card_id for c in col["cards"])


async def test_delete_nonexistent_card_returns_404(db_client):
    assert (await db_client.delete("/api/board/cards/99999")).status_code == 404


async def test_delete_card_requires_auth(anon_client):
    assert (await anon_client.delete("/api/board/cards/1")).status_code == 401


# ── card move ─────────────────────────────────────────────────────────────────


async def test_move_card_to_another_column(db_client):
    cols = (await db_client.get("/api/board")).json()["columns"]
    src_id, dst_id = cols[0]["id"], cols[1]["id"]
    card_id = (
        await db_client.post("/api/board/cards", json={"column_id": src_id, "title": "Moving"})
    ).json()["id"]

    r = await db_client.patch(
        f"/api/board/cards/{card_id}/move", json={"target_column_id": dst_id, "position": 0}
    )
    assert r.status_code == 200
    updated = r.json()
    assert any(
        c["id"] == card_id
        for c in next(c for c in updated["columns"] if c["id"] == dst_id)["cards"]
    )
    assert not any(
        c["id"] == card_id
        for c in next(c for c in updated["columns"] if c["id"] == src_id)["cards"]
    )


async def test_move_card_invalid_target_returns_404(db_client):
    col_id = (await db_client.get("/api/board")).json()["columns"][0]["id"]
    card_id = (
        await db_client.post("/api/board/cards", json={"column_id": col_id, "title": "x"})
    ).json()["id"]
    r = await db_client.patch(
        f"/api/board/cards/{card_id}/move", json={"target_column_id": 99999, "position": 0}
    )
    assert r.status_code == 404


async def test_move_nonexistent_card_returns_404(db_client):
    col_id = (await db_client.get("/api/board")).json()["columns"][0]["id"]
    r = await db_client.patch(
        "/api/board/cards/99999/move", json={"target_column_id": col_id, "position": 0}
    )
    assert r.status_code == 404


async def test_move_card_requires_auth(anon_client):
    r = await anon_client.patch(
        "/api/board/cards/1/move", json={"target_column_id": 2, "position": 0}
    )
    assert r.status_code == 401


# ── column rename ─────────────────────────────────────────────────────────────


async def test_rename_column(db_client):
    col_id = (await db_client.get("/api/board")).json()["columns"][0]["id"]
    r = await db_client.patch(f"/api/board/columns/{col_id}", json={"title": "Renamed"})
    assert r.status_code == 200
    assert r.json()["title"] == "Renamed"
    col = next(
        c for c in (await db_client.get("/api/board")).json()["columns"] if c["id"] == col_id
    )
    assert col["title"] == "Renamed"


async def test_rename_nonexistent_column_returns_404(db_client):
    assert (
        await db_client.patch("/api/board/columns/99999", json={"title": "x"})
    ).status_code == 404


async def test_rename_column_requires_auth(anon_client):
    assert (await anon_client.patch("/api/board/columns/1", json={"title": "x"})).status_code == 401


async def test_get_board_user_not_found_returns_404(db_client):
    token = _token_for("nonexistent")
    db_client.cookies.set("auth_token", token)
    r = await db_client.get("/api/board")
    assert r.status_code == 404
