from dataclasses import dataclass

from sqlalchemy import case, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.models import Match, Project, User
from it_matcher.repositories.matching import CandidateView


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

    async def list_for(self, *, viewer_id: int) -> list[CandidateView]:
        other_id = case(
            (Match.user1_id == viewer_id, Match.user2_id),
            else_=Match.user1_id,
        )
        stmt = (
            select(User, Project)
            .select_from(Match)
            .join(User, User.tg_id == other_id)
            .outerjoin(Project, Project.user_id == User.tg_id)
            .where(
                or_(
                    Match.user1_id == viewer_id,
                    Match.user2_id == viewer_id,
                ),
            )
            .order_by(Match.created_at.asc(), Match.id.asc())
        )
        rows = (await self._session.execute(stmt)).all()
        return [CandidateView(user=user, project=project) for user, project in rows]
