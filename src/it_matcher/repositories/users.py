from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.enums import Language
from it_matcher.db.models import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert(
        self,
        *,
        tg_id: int,
        username: str | None,
        language_code: Language,
    ) -> User:
        base_stmt = insert(User).values(
            tg_id=tg_id,
            username=username,
            language_code=language_code,
        )
        stmt = (
            base_stmt.on_conflict_do_update(
                index_elements=[User.tg_id],
                set_={"username": base_stmt.excluded.username},
            )
            .returning(User)
            .execution_options(populate_existing=True)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one()

    async def get(self, tg_id: int) -> User | None:
        return await self._session.get(User, tg_id)
