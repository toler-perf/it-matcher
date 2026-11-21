from collections.abc import Awaitable, Callable

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.enums import Role
from it_matcher.db.models import Project, User, ViewedProfile
from it_matcher.repositories.likes import LikeRepository
from it_matcher.repositories.matches import MatchRepository
from it_matcher.repositories.viewed_profiles import ViewedProfileRepository
from it_matcher.services import MatchingService

UserFactory = Callable[..., Awaitable[User]]
ProjectFactory = Callable[..., Awaitable[Project]]


async def test_next_profile_joins_project_for_candidate(
    session: AsyncSession,
    user_factory: UserFactory,
    project_factory: ProjectFactory,
) -> None:
    viewer = await user_factory(has_project=False)
    candidate = await user_factory(
        has_project=True,
        role=Role.INFLUENCER,
        looking_for_role=Role.IT_SPECIALIST,
    )
    project = await project_factory(candidate)

    result = await MatchingService(session).next_profile(viewer)

    assert result is not None
    assert result.user.tg_id == candidate.tg_id
    assert result.project is not None
    assert result.project.id == project.id


@pytest.mark.parametrize("viewer_has_project", [True, False])
async def test_next_profile_ignores_project_status(
    session: AsyncSession,
    user_factory: UserFactory,
    viewer_has_project: bool,
) -> None:
    viewer = await user_factory(has_project=viewer_has_project)
    same_status = await user_factory(
        has_project=viewer_has_project,
        role=Role.INFLUENCER,
        looking_for_role=Role.IT_SPECIALIST,
    )
    opposite_status = await user_factory(
        has_project=not viewer_has_project,
        role=Role.INFLUENCER,
        looking_for_role=Role.IT_SPECIALIST,
    )

    result = await MatchingService(session).next_profile(viewer)

    assert result is not None
    assert result.user.tg_id == same_status.tg_id
    assert result.user.tg_id != opposite_status.tg_id


async def test_next_profile_allows_candidate_without_project(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    viewer = await user_factory(has_project=False)
    candidate = await user_factory(
        has_project=True,
        role=Role.INFLUENCER,
        looking_for_role=Role.IT_SPECIALIST,
    )

    result = await MatchingService(session).next_profile(viewer)

    assert result is not None
    assert result.user.tg_id == candidate.tg_id
    assert result.project is None


async def test_next_profile_ignores_roles(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    viewer = await user_factory(has_project=False)
    candidate = await user_factory(
        has_project=True,
        role=Role.IT_SPECIALIST,
        looking_for_role=Role.INFLUENCER,
    )

    result = await MatchingService(session).next_profile(viewer)

    assert result is not None
    assert result.user.tg_id == candidate.tg_id


async def test_next_profile_allows_viewer_without_looking_for_role(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    viewer = await user_factory(has_project=False, looking_for_role=None)
    candidate = await user_factory(
        has_project=True,
        role=Role.INFLUENCER,
        looking_for_role=None,
    )

    result = await MatchingService(session).next_profile(viewer)

    assert result is not None
    assert result.user.tg_id == candidate.tg_id


async def test_next_profile_skips_inactive_and_viewed_candidates(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    viewer = await user_factory(has_project=False)
    inactive = await user_factory(
        has_project=True,
        role=Role.INFLUENCER,
        looking_for_role=Role.IT_SPECIALIST,
        is_active=False,
    )
    viewed = await user_factory(
        has_project=True,
        role=Role.INFLUENCER,
        looking_for_role=Role.IT_SPECIALIST,
    )
    available = await user_factory(
        has_project=True,
        role=Role.INFLUENCER,
        looking_for_role=Role.IT_SPECIALIST,
    )
    await ViewedProfileRepository(session).mark(
        viewer_id=viewer.tg_id,
        viewed_id=viewed.tg_id,
    )

    result = await MatchingService(session).next_profile(viewer)

    assert result is not None
    assert result.user.tg_id == available.tg_id
    assert result.user.tg_id not in {inactive.tg_id, viewed.tg_id}


async def test_next_profile_resets_viewed_cycle(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    viewer = await user_factory(has_project=False)
    candidate = await user_factory(
        has_project=True,
        role=Role.INFLUENCER,
        looking_for_role=Role.IT_SPECIALIST,
    )
    await ViewedProfileRepository(session).mark(
        viewer_id=viewer.tg_id,
        viewed_id=candidate.tg_id,
    )

    result = await MatchingService(session).next_profile(viewer)

    assert result is not None
    assert result.user.tg_id == candidate.tg_id
    remaining = await session.scalar(
        select(func.count())
        .select_from(ViewedProfile)
        .where(ViewedProfile.viewer_id == viewer.tg_id),
    )
    assert remaining == 0


async def test_next_profile_returns_none_without_candidates(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    viewer = await user_factory(has_project=False)

    result = await MatchingService(session).next_profile(viewer)

    assert result is None


async def test_next_profile_returns_none_for_incomplete_viewer(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    viewer = await user_factory(has_project=None)
    await user_factory(
        has_project=True,
        role=Role.INFLUENCER,
        looking_for_role=Role.IT_SPECIALIST,
    )

    result = await MatchingService(session).next_profile(viewer)

    assert result is None


async def test_next_profile_skips_incomplete_candidates(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    viewer = await user_factory(has_project=False)
    await user_factory(
        has_project=True,
        role=Role.INFLUENCER,
        looking_for_role=Role.IT_SPECIALIST,
        name=None,
    )
    await user_factory(
        has_project=True,
        role=Role.INFLUENCER,
        looking_for_role=Role.IT_SPECIALIST,
        photo_file_id=None,
    )
    await user_factory(
        has_project=True,
        role=Role.INFLUENCER,
        looking_for_role=Role.IT_SPECIALIST,
        bio=None,
    )

    result = await MatchingService(session).next_profile(viewer)

    assert result is None


async def test_react_like_creates_match_and_marks_viewed(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    viewer = await user_factory()
    partner = await user_factory()
    await LikeRepository(session).upsert(
        user1_id=partner.tg_id,
        user2_id=viewer.tg_id,
    )

    outcome = await MatchingService(session).react(
        viewer,
        partner.tg_id,
        liked=True,
    )

    assert outcome is not None
    assert outcome.liked is True
    assert outcome.matched is True
    assert outcome.match_created is True
    assert outcome.like_created is True
    assert outcome.partner.tg_id == partner.tg_id

    match = await MatchRepository(session).get_between(
        user_a_id=viewer.tg_id,
        user_b_id=partner.tg_id,
    )
    assert match is not None
    assert match.user1_id == min(viewer.tg_id, partner.tg_id)
    assert match.user2_id == max(viewer.tg_id, partner.tg_id)

    viewed = await session.scalar(
        select(func.count())
        .select_from(ViewedProfile)
        .where(
            ViewedProfile.viewer_id == viewer.tg_id,
            ViewedProfile.viewed_id == partner.tg_id,
        ),
    )
    assert viewed == 1


async def test_react_dislike_marks_viewed_without_like(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    viewer = await user_factory()
    partner = await user_factory()

    outcome = await MatchingService(session).react(
        viewer,
        partner.tg_id,
        liked=False,
    )

    assert outcome is not None
    assert outcome.liked is False
    assert outcome.matched is False
    assert (
        await LikeRepository(session).get(
            user1_id=viewer.tg_id,
            user2_id=partner.tg_id,
        )
        is None
    )
    viewed = await session.scalar(
        select(func.count())
        .select_from(ViewedProfile)
        .where(
            ViewedProfile.viewer_id == viewer.tg_id,
            ViewedProfile.viewed_id == partner.tg_id,
        ),
    )
    assert viewed == 1


async def test_react_rejects_self_and_inactive_targets(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    viewer = await user_factory()
    inactive = await user_factory(is_active=False)
    service = MatchingService(session)

    assert await service.react(viewer, viewer.tg_id, liked=True) is None
    assert await service.react(viewer, inactive.tg_id, liked=True) is None
