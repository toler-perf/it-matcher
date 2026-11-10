from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.models import Match


@dataclass(slots=True)
class MatchCreateResult:
    match: Match | None
    created: bool


class MatchRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, *, user_a_id: int, user_b_id: int) -> MatchCreateResult:
        if user_a_id == user_b_id:
            raise ValueError("Cannot create a match with the same user")

        user1_id, user2_id = sorted((user_a_id, user_b_id))
        stmt = (
            insert(Match)
            .values(user1_id=user1_id, user2_id=user2_id)
            .on_conflict_do_nothing(
                index_elements=[Match.user1_id, Match.user2_id],
            )
            .returning(Match)
        )
        match = (await self._session.execute(stmt)).scalar_one_or_none()
        if match is not None:
            return MatchCreateResult(match=match, created=True)

        existing = await self.get_between(user_a_id=user_a_id, user_b_id=user_b_id)
        return MatchCreateResult(match=existing, created=False)

    async def get_between(self, *, user_a_id: int, user_b_id: int) -> Match | None:
        user1_id, user2_id = sorted((user_a_id, user_b_id))
        result = await self._session.execute(
            select(Match).where(
                Match.user1_id == user1_id,
                Match.user2_id == user2_id,
            ),
        )
        return result.scalar_one_or_none()
