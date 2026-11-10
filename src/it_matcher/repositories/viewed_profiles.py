from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.models import ViewedProfile


class ViewedProfileRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def mark(self, *, viewer_id: int, viewed_id: int) -> None:
        stmt = (
            insert(ViewedProfile)
            .values(viewer_id=viewer_id, viewed_id=viewed_id)
            .on_conflict_do_nothing(
                index_elements=[ViewedProfile.viewer_id, ViewedProfile.viewed_id],
            )
        )
        await self._session.execute(stmt)

    async def clear_for_viewer(self, viewer_id: int) -> None:
        await self._session.execute(
            delete(ViewedProfile).where(ViewedProfile.viewer_id == viewer_id),
        )
