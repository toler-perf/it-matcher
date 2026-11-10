from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from unittest.mock import AsyncMock

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.models import Like, Match, Project, User
from it_matcher.i18n import get_translator
from it_matcher.repositories.likes import LikeRepository
from it_matcher.repositories.matches import MatchRepository
from it_matcher.services import LikesService, MatchingService
from it_matcher.utils import clamp_index
from it_matcher.utils.notifications import notify_partner

UserFactory = Callable[..., Awaitable[User]]
ProjectFactory = Callable[..., Awaitable[Project]]


async def _create_like(
    session: AsyncSession,
    *,
    user1: User,
    user2: User,
    dismissed: bool = False,
    created_at: datetime | None = None,
) -> Like:
    like = Like(
        user1_id=user1.tg_id,
        user2_id=user2.tg_id,
        is_dismissed=dismissed,
    )
    if created_at is not None:
        like.created_at = created_at
    session.add(like)
    await session.flush()
    return like


async def test_incoming_shows_only_unprocessed_likes(
    session: AsyncSession,
    user_factory: UserFactory,
    project_factory: ProjectFactory,
) -> None:
    viewer = await user_factory()
    active_liker = await user_factory()
    dismissed_liker = await user_factory()
    outgoing_liker = await user_factory()
    matched_liker = await user_factory()
    inactive_liker = await user_factory(is_active=False)

    await _create_like(session, user1=active_liker, user2=viewer)
    await _create_like(session, user1=dismissed_liker, user2=viewer, dismissed=True)
    await _create_like(session, user1=outgoing_liker, user2=viewer)
    await _create_like(session, user1=viewer, user2=outgoing_liker)
    await _create_like(session, user1=matched_liker, user2=viewer)
    await _create_like(session, user1=viewer, user2=matched_liker)
    await _create_like(session, user1=inactive_liker, user2=viewer)
    project = await project_factory(active_liker)

    items = await LikesService(session).incoming(viewer.tg_id)

    assert [item.user.tg_id for item in items] == [active_liker.tg_id]
    assert items[0].project is not None
    assert items[0].project.id == project.id


async def test_incoming_orders_likes_by_created_at(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    viewer = await user_factory()
    later_liker = await user_factory()
    earlier_liker = await user_factory()
    await _create_like(
        session,
        user1=later_liker,
        user2=viewer,
        created_at=datetime(2024, 1, 2, tzinfo=UTC),
    )
    await _create_like(
        session,
        user1=earlier_liker,
        user2=viewer,
        created_at=datetime(2024, 1, 1, tzinfo=UTC),
    )

    items = await LikesService(session).incoming(viewer.tg_id)

    assert [item.user.tg_id for item in items] == [
        earlier_liker.tg_id,
        later_liker.tg_id,
    ]


async def test_respond_dislike_hides_incoming_like(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    viewer = await user_factory()
    liker = await user_factory()
    await _create_like(session, user1=liker, user2=viewer)
    service = LikesService(session)

    outcome = await service.respond(viewer, liker.tg_id, liked=False)

    assert outcome is not None
    assert outcome.liked is False
    assert outcome.matched is False
    dismissed = await session.scalar(
        select(Like.is_dismissed).where(
            Like.user1_id == liker.tg_id,
            Like.user2_id == viewer.tg_id,
        ),
    )
    assert dismissed is True
    assert await service.incoming(viewer.tg_id) == []
    assert await service.respond(viewer, liker.tg_id, liked=False) is None
    assert (
        await MatchRepository(session).get_between(
            user_a_id=viewer.tg_id,
            user_b_id=liker.tg_id,
        )
        is None
    )


async def test_respond_like_creates_match(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    viewer = await user_factory()
    liker = await user_factory()
    await _create_like(session, user1=liker, user2=viewer)
    service = LikesService(session)

    outcome = await service.respond(viewer, liker.tg_id, liked=True)

    assert outcome is not None
    assert outcome.liked is True
    assert outcome.matched is True
    assert outcome.match_created is True
    assert outcome.like_created is True
    assert outcome.partner.tg_id == liker.tg_id

    outgoing = await LikeRepository(session).get(
        user1_id=viewer.tg_id,
        user2_id=liker.tg_id,
    )
    assert outgoing is not None

    match = await MatchRepository(session).get_between(
        user_a_id=viewer.tg_id,
        user_b_id=liker.tg_id,
    )
    assert match is not None
    assert match.user1_id == min(viewer.tg_id, liker.tg_id)
    assert match.user2_id == max(viewer.tg_id, liker.tg_id)
    assert await service.incoming(viewer.tg_id) == []


async def test_respond_like_is_idempotent(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    viewer = await user_factory()
    liker = await user_factory()
    await _create_like(session, user1=liker, user2=viewer)
    service = LikesService(session)

    first = await service.respond(viewer, liker.tg_id, liked=True)
    second = await service.respond(viewer, liker.tg_id, liked=True)

    assert first is not None
    assert second is not None
    assert first.match_created is True
    assert second.matched is True
    assert second.match_created is False
    assert second.like_created is False
    assert second.like_reactivated is False

    match_count = await session.scalar(select(func.count()).select_from(Match))
    assert match_count == 1
    like_count = await session.scalar(
        select(func.count())
        .select_from(Like)
        .where(
            Like.user1_id == viewer.tg_id,
            Like.user2_id == liker.tg_id,
        ),
    )
    assert like_count == 1


async def test_repeated_like_reactivates_dismissed_incoming(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    viewer = await user_factory()
    liker = await user_factory()
    await _create_like(session, user1=liker, user2=viewer)
    likes = LikesService(session)
    await likes.respond(viewer, liker.tg_id, liked=False)
    assert await likes.incoming(viewer.tg_id) == []

    outcome = await MatchingService(session).react(
        liker,
        viewer.tg_id,
        liked=True,
    )

    assert outcome is not None
    assert outcome.like_reactivated is True
    items = await likes.incoming(viewer.tg_id)
    assert [item.user.tg_id for item in items] == [liker.tg_id]


async def test_notify_partner_sends_like_notification(
    session: AsyncSession,
    user_factory: UserFactory,
    bot: AsyncMock,
) -> None:
    viewer = await user_factory()
    partner = await user_factory()

    outcome = await MatchingService(session).react(viewer, partner.tg_id, liked=True)

    assert outcome is not None
    await notify_partner(bot, outcome)

    bot.send_message.assert_awaited_once_with(
        partner.tg_id,
        get_translator(partner.language_code)("notifications.liked"),
        reply_markup=None,
    )


async def test_notify_partner_sends_match_notification(
    session: AsyncSession,
    user_factory: UserFactory,
    bot: AsyncMock,
) -> None:
    viewer = await user_factory()
    partner = await user_factory()
    await LikeRepository(session).upsert(user1_id=partner.tg_id, user2_id=viewer.tg_id)

    outcome = await MatchingService(session).react(viewer, partner.tg_id, liked=True)

    assert outcome is not None
    assert outcome.match_created is True
    await notify_partner(bot, outcome)

    bot.send_message.assert_awaited_once_with(
        partner.tg_id,
        get_translator(partner.language_code)("notifications.matched"),
        reply_markup=None,
    )


async def test_notify_partner_skips_duplicate_like(
    session: AsyncSession,
    user_factory: UserFactory,
    bot: AsyncMock,
) -> None:
    viewer = await user_factory()
    partner = await user_factory()
    service = MatchingService(session)
    first = await service.react(viewer, partner.tg_id, liked=True)
    second = await service.react(viewer, partner.tg_id, liked=True)

    assert first is not None
    assert second is not None
    assert second.like_created is False
    assert second.like_reactivated is False
    await notify_partner(bot, second)

    bot.send_message.assert_not_awaited()


async def test_notify_partner_without_bot_does_nothing(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    viewer = await user_factory()
    partner = await user_factory()

    outcome = await MatchingService(session).react(viewer, partner.tg_id, liked=True)

    assert outcome is not None
    await notify_partner(None, outcome)


def test_clamp_index_handles_out_of_range_values() -> None:
    assert clamp_index(-5, 3) == 0
    assert clamp_index(0, 3) == 0
    assert clamp_index(2, 3) == 2
    assert clamp_index(10, 3) == 2
    assert clamp_index(0, 0) == 0
