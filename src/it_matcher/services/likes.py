from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.models import User
from it_matcher.repositories.likes import LikeRepository
from it_matcher.repositories.matches import MatchRepository
from it_matcher.repositories.matching import CandidateView
from it_matcher.repositories.users import UserRepository
from it_matcher.services.matching import ReactionOutcome


class LikesService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._likes = LikeRepository(session)
        self._matches = MatchRepository(session)
        self._users = UserRepository(session)

    async def incoming(self, viewer_id: int) -> list[CandidateView]:
        return await self._likes.list_incoming(viewer_id=viewer_id)

    async def respond(
        self,
        viewer: User,
        liker_id: int,
        *,
        liked: bool,
    ) -> ReactionOutcome | None:
        incoming = await self._likes.get(
            user1_id=liker_id,
            user2_id=viewer.tg_id,
        )
        if incoming is None or incoming.is_dismissed:
            return None

        liker = await self._users.get(liker_id)
        if liker is None or not liker.is_active or liker.tg_id == viewer.tg_id:
            return None

        if not liked:
            await self._likes.dismiss(
                user1_id=liker_id,
                user2_id=viewer.tg_id,
            )
            await self._session.flush()
            return ReactionOutcome(
                liked=False,
                matched=False,
                match_created=False,
                like_created=False,
                like_reactivated=False,
                partner=liker,
            )

        upsert = await self._likes.upsert(
            user1_id=viewer.tg_id,
            user2_id=liker_id,
        )
        match_result = await self._matches.create(
            user_a_id=viewer.tg_id,
            user_b_id=liker_id,
        )
        if match_result.created and incoming.is_dismissed:
            incoming.is_dismissed = False

        await self._session.flush()
        return ReactionOutcome(
            liked=True,
            matched=match_result.match is not None,
            match_created=match_result.created,
            like_created=upsert.created,
            like_reactivated=upsert.reactivated,
            partner=liker,
        )
