from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.models import Match, Project, User
from it_matcher.repositories.matches import MatchRepository
from it_matcher.services import MatchesService

UserFactory = Callable[..., Awaitable[User]]
ProjectFactory = Callable[..., Awaitable[Project]]


async def _create_match(
    session: AsyncSession,
    user_a: User,
    user_b: User,
    *,
    created_at: datetime | None = None,
) -> Match:
    result = await MatchRepository(session).create(
        user_a_id=user_a.tg_id,
        user_b_id=user_b.tg_id,
    )
    assert result.match is not None
    if created_at is not None:
        result.match.created_at = created_at
        await session.flush()
    return result.match


async def test_list_matches_returns_partner_in_both_directions(
    session: AsyncSession,
    user_factory: UserFactory,
    project_factory: ProjectFactory,
) -> None:
    first = await user_factory()
    second = await user_factory()
    project = await project_factory(second)
    await _create_match(session, first, second)
    service = MatchesService(session)

    first_view = await service.list_matches(first.tg_id)
    second_view = await service.list_matches(second.tg_id)

    assert [item.user.tg_id for item in first_view] == [second.tg_id]
    assert first_view[0].project is not None
    assert first_view[0].project.id == project.id
    assert [item.user.tg_id for item in second_view] == [first.tg_id]
    assert second_view[0].project is None


async def test_create_match_normalizes_pair_and_is_idempotent(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    lower = await user_factory(tg_id=100)
    higher = await user_factory(tg_id=200)
    repository = MatchRepository(session)

    first = await repository.create(
        user_a_id=higher.tg_id,
        user_b_id=lower.tg_id,
    )
    second = await repository.create(
        user_a_id=lower.tg_id,
        user_b_id=higher.tg_id,
    )

    assert first.match is not None
    assert second.match is not None
    assert first.created is True
    assert second.created is False
    assert first.match.id == second.match.id
    assert first.match.user1_id == lower.tg_id
    assert first.match.user2_id == higher.tg_id
    count = await session.scalar(select(func.count()).select_from(Match))
    assert count == 1


async def test_list_matches_joins_projects_and_orders_by_created_at(
    session: AsyncSession,
    user_factory: UserFactory,
    project_factory: ProjectFactory,
) -> None:
    viewer = await user_factory()
    with_project = await user_factory()
    without_project = await user_factory()
    project = await project_factory(with_project)
    await _create_match(
        session,
        viewer,
        with_project,
        created_at=datetime(2024, 1, 2, tzinfo=UTC),
    )
    await _create_match(
        session,
        viewer,
        without_project,
        created_at=datetime(2024, 1, 1, tzinfo=UTC),
    )

    items = await MatchesService(session).list_matches(viewer.tg_id)

    assert [item.user.tg_id for item in items] == [
        without_project.tg_id,
        with_project.tg_id,
    ]
    assert items[0].project is None
    assert items[1].project is not None
    assert items[1].project.id == project.id


async def test_list_matches_returns_empty_list_without_matches(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    viewer = await user_factory()

    items = await MatchesService(session).list_matches(viewer.tg_id)

    assert items == []
