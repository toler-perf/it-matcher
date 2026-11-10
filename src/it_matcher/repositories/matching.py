from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.models import Project, User, ViewedProfile


@dataclass(slots=True)
class CandidateView:
    user: User
    project: Project | None


class MatchingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_candidate(self, viewer: User) -> CandidateView | None:
        if (
            viewer.has_project is None
            or viewer.role is None
            or viewer.looking_for_role is None
        ):
            return None

        viewed_ids = select(ViewedProfile.viewed_id).where(
            ViewedProfile.viewer_id == viewer.tg_id,
        )
        stmt = (
            select(User, Project)
            .outerjoin(Project, Project.user_id == User.tg_id)
            .where(
                User.tg_id != viewer.tg_id,
                User.is_active.is_(True),
                User.has_project == (not viewer.has_project),
                User.role == viewer.looking_for_role,
                User.looking_for_role == viewer.role,
                User.name.is_not(None),
                User.photo_file_id.is_not(None),
                User.bio.is_not(None),
                User.tg_id.not_in(viewed_ids),
            )
            .order_by(User.created_at.asc(), User.tg_id.asc())
            .limit(1)
        )
        row = (await self._session.execute(stmt)).first()
        if row is None:
            return None

        user, project = row
        return CandidateView(user=user, project=project)
