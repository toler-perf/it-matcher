from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.enums import Role
from it_matcher.db.models import User
from it_matcher.repositories.projects import ProjectRepository


@dataclass(slots=True)
class ProjectData:
    name: str
    description: str
    link: str


def is_onboarded(user: User) -> bool:
    return (
        user.name is not None
        and user.photo_file_id is not None
        and user.bio is not None
        and user.role is not None
        and user.looking_for_role is not None
        and user.has_project is not None
    )


class OnboardingService:
    def __init__(self, session: AsyncSession) -> None:
        self._projects = ProjectRepository(session)

    async def complete(
        self,
        user: User,
        *,
        name: str,
        photo_file_id: str,
        bio: str,
        role: Role,
        has_project: bool,
        looking_for_role: Role,
        project: ProjectData | None,
    ) -> None:
        user.name = name
        user.photo_file_id = photo_file_id
        user.bio = bio
        user.role = role
        user.has_project = has_project
        user.looking_for_role = looking_for_role
        user.is_active = True

        if project is not None:
            await self._projects.upsert(
                user_id=user.tg_id,
                name=project.name,
                description=project.description,
                link=project.link,
            )
        else:
            await self._projects.delete_for_user(user.tg_id)
