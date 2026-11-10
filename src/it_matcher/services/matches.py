from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.repositories.matches import MatchRepository
from it_matcher.repositories.matching import CandidateView


class MatchesService:
    def __init__(self, session: AsyncSession) -> None:
        self._matches = MatchRepository(session)

    async def list_matches(self, viewer_id: int) -> list[CandidateView]:
        return await self._matches.list_for(viewer_id=viewer_id)
