from pathlib import Path
from typing import AsyncGenerator

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.models import Base, Board, Column, User

_DEFAULT_COLUMNS = ["Backlog", "Discovery", "In Progress", "Review", "Done"]

DB_PATH = Path("data/pm.db")
DB_URL = f"sqlite+aiosqlite:///{DB_PATH}"

engine = create_async_engine(DB_URL, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


# Enable foreign key enforcement for every new SQLite connection.
@event.listens_for(engine.sync_engine, "connect")
def _set_fk_pragma(dbapi_conn, _):
    dbapi_conn.execute("PRAGMA foreign_keys = ON")


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session


async def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            text("SELECT id FROM users WHERE username = 'user' LIMIT 1")
        )
        row = result.fetchone()
        if row is None:
            user = User(username="user")
            session.add(user)
            await session.flush()
            user_id = user.id
        else:
            user_id = row[0]

        result = await session.execute(
            text("SELECT id FROM boards WHERE user_id = :uid LIMIT 1"), {"uid": user_id}
        )
        if result.fetchone() is None:
            board = Board(user_id=user_id, name="My Board")
            session.add(board)
            await session.flush()
            for pos, title in enumerate(_DEFAULT_COLUMNS):
                session.add(Column(board_id=board.id, title=title, position=pos))

        await session.commit()
