# ruff: noqa: E402

import asyncio
import os
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from itertools import count
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Bot
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://it_matcher:it_matcher@localhost:5433/it_matcher_test",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ.setdefault("BOT_TOKEN", "test-token")

from it_matcher.db.enums import Language, Role
from it_matcher.db.models import Project, User

ROOT = Path(__file__).resolve().parents[1]
_DATABASE_NAME_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

UserFactory = Callable[..., Awaitable[User]]
ProjectFactory = Callable[..., Awaitable[Project]]


async def _ensure_database() -> None:
    url = make_url(TEST_DATABASE_URL)
    database = url.database
    if database is None or not _DATABASE_NAME_PATTERN.fullmatch(database):
        raise RuntimeError(f"Invalid test database name: {database!r}")

    admin_engine = create_async_engine(
        url.set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        poolclass=NullPool,
    )
    try:
        async with admin_engine.connect() as connection:
            exists = await connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": database},
            )
            if exists is None:
                await connection.execute(text(f'CREATE DATABASE "{database}"'))
    finally:
        await admin_engine.dispose()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def prepared_database() -> AsyncIterator[None]:
    await _ensure_database()

    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "alembic"))
    await asyncio.to_thread(command.upgrade, config, "head")

    yield


@pytest_asyncio.fixture
async def engine(prepared_database: None) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    async with engine.connect() as connection:
        transaction = await connection.begin()
        db_session = AsyncSession(
            bind=connection,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        try:
            yield db_session
        finally:
            await db_session.close()
            await transaction.rollback()


@pytest.fixture
def user_factory(session: AsyncSession) -> UserFactory:
    next_tg_id = count(1000)

    async def create(**overrides: Any) -> User:
        tg_id = next(next_tg_id)
        values: dict[str, Any] = {
            "tg_id": tg_id,
            "username": f"user{tg_id}",
            "name": "Test User",
            "language_code": Language.RU,
            "role": Role.IT_SPECIALIST,
            "looking_for_role": Role.INFLUENCER,
            "has_project": False,
            "bio": "Test bio",
            "photo_file_id": "photo-file-id",
            "is_active": True,
        }
        values.update(overrides)
        user = User(**values)
        session.add(user)
        await session.flush()
        return user

    return create


@pytest.fixture
def project_factory(session: AsyncSession) -> ProjectFactory:
    async def create(user: User, **overrides: Any) -> Project:
        values: dict[str, Any] = {
            "user_id": user.tg_id,
            "name": "Test project",
            "description": "Test project description",
            "link": "https://example.com",
        }
        values.update(overrides)
        project = Project(**values)
        session.add(project)
        await session.flush()
        return project

    return create


@pytest.fixture
def bot() -> AsyncMock:
    return AsyncMock(spec=Bot)
