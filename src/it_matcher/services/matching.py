from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.models import User
from it_matcher.repositories.likes import LikeRepository
from it_matcher.repositories.matches import MatchRepository
from it_matcher.repositories.matching import CandidateView, MatchingRepository
from it_matcher.repositories.users import UserRepository
from it_matcher.repositories.viewed_profiles import ViewedProfileRepository


@dataclass(slots=True)
class ReactionOutcome:
    liked: bool
    matched: bool
    match_created: bool
    like_created: bool
    like_reactivated: bool
    partner: User


class MatchingService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._users = UserRepository(session)
        self._viewed = ViewedProfileRepository(session)
        self._likes = LikeRepository(session)
        self._matches = MatchRepository(session)
        self._matching = MatchingRepository(session)

    async def next_profile(self, viewer: User) -> CandidateView | None:
        candidate = await self._matching.find_candidate(viewer)
        if candidate is not None:
            return candidate

        await self._viewed.clear_for_viewer(viewer.tg_id)
        return await self._matching.find_candidate(viewer)

    async def react(
        self,
        viewer: User,
        target_id: int,
        *,
        liked: bool,
    ) -> ReactionOutcome | None:
        target = await self._users.get(target_id)
        if target is None or not target.is_active or target.tg_id == viewer.tg_id:
            return None

        await self._viewed.mark(viewer_id=viewer.tg_id, viewed_id=target.tg_id)
        if not liked:
            return ReactionOutcome(
                liked=False,
                matched=False,
                match_created=False,
                like_created=False,
                like_reactivated=False,
                partner=target,
            )

        upsert = await self._likes.upsert(
            user1_id=viewer.tg_id,
            user2_id=target.tg_id,
        )
        reverse = await self._likes.get(
            user1_id=target.tg_id,
            user2_id=viewer.tg_id,
        )

        matched = False
        match_created = False
        if reverse is not None:
            match_result = await self._matches.create(
                user_a_id=viewer.tg_id,
                user_b_id=target.tg_id,
            )
            matched = match_result.match is not None
            match_created = match_result.created
            if match_created and reverse.is_dismissed:
                reverse.is_dismissed = False

        await self._session.flush()
        return ReactionOutcome(
            liked=True,
            matched=matched,
            match_created=match_created,
            like_created=upsert.created,
            like_reactivated=upsert.reactivated,
            partner=target,
        )
