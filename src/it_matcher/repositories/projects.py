from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.models import Project


class ProjectRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert(
        self,
        *,
        user_id: int,
        name: str,
        description: str,
        link: str,
    ) -> Project:
        base_stmt = insert(Project).values(
            user_id=user_id,
            name=name,
            description=description,
            link=link,
        )
        stmt = (
            base_stmt.on_conflict_do_update(
                index_elements=[Project.user_id],
                set_={
                    "name": base_stmt.excluded.name,
                    "description": base_stmt.excluded.description,
                    "link": base_stmt.excluded.link,
                },
            )
            .returning(Project)
            .execution_options(populate_existing=True)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one()

    async def delete_for_user(self, user_id: int) -> None:
        await self._session.execute(delete(Project).where(Project.user_id == user_id))

    async def get_by_user(self, user_id: int) -> Project | None:
        result = await self._session.execute(
            select(Project).where(Project.user_id == user_id),
        )
        return result.scalar_one_or_none()
