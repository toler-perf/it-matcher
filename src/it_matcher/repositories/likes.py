from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, literal_column, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.models import Like


@dataclass(slots=True)
class LikeUpsertResult:
    like: Like
    created: bool
    reactivated: bool


class LikeRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert(self, *, user1_id: int, user2_id: int) -> LikeUpsertResult:
        base_stmt = insert(Like).values(user1_id=user1_id, user2_id=user2_id)
        stmt: Any = (
            base_stmt.on_conflict_do_update(
                index_elements=[Like.user1_id, Like.user2_id],
                set_={"is_dismissed": False, "created_at": func.now()},
                where=Like.is_dismissed.is_(True),
            )
            .returning(Like, literal_column("xmax = 0").label("created"))
        )
        row = (await self._session.execute(stmt)).first()
        if row is None:
            like = await self.get(user1_id=user1_id, user2_id=user2_id)
            if like is None:
                raise RuntimeError("Like upsert did not return a row")
            return LikeUpsertResult(like=like, created=False, reactivated=False)

        like, created = row
        return LikeUpsertResult(
            like=like,
            created=bool(created),
            reactivated=not bool(created),
        )

    async def get(self, *, user1_id: int, user2_id: int) -> Like | None:
        result = await self._session.execute(
            select(Like).where(
                Like.user1_id == user1_id,
                Like.user2_id == user2_id,
            ),
        )
        return result.scalar_one_or_none()

    async def dismiss(self, *, user1_id: int, user2_id: int) -> None:
        await self._session.execute(
            update(Like)
            .where(
                Like.user1_id == user1_id,
                Like.user2_id == user2_id,
            )
            .values(is_dismissed=True),
        )
