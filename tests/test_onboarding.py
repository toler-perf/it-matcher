from collections.abc import Awaitable, Callable

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.enums import Role
from it_matcher.db.models import Project, User
from it_matcher.repositories.projects import ProjectRepository
from it_matcher.services import OnboardingService, ProjectData, is_onboarded
from it_matcher.utils import normalize_url

UserFactory = Callable[..., Awaitable[User]]
ProjectFactory = Callable[..., Awaitable[Project]]

PROJECT = ProjectData(
    name="Co-founder search",
    description="Bot that matches IT specialists with founders",
    link="https://example.com/project",
)


async def test_is_onboarded_requires_every_profile_field(
    user_factory: UserFactory,
) -> None:
    complete = await user_factory()
    assert is_onboarded(complete) is True

    for field in (
        "name",
        "photo_file_id",
        "bio",
        "role",
        "looking_for_role",
        "has_project",
    ):
        incomplete = await user_factory(**{field: None})
        assert is_onboarded(incomplete) is False


async def test_complete_persists_profile_and_project(
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    user = await user_factory(is_active=False)

    await OnboardingService(session).complete(
        user,
        name="Alice",
        photo_file_id="photo-file-id",
        bio="Backend developer looking for a project",
        role=Role.IT_SPECIALIST,
        has_project=True,
        looking_for_role=Role.INFLUENCER,
        project=PROJECT,
    )

    assert user.name == "Alice"
    assert user.photo_file_id == "photo-file-id"
    assert user.bio == "Backend developer looking for a project"
    assert user.role is Role.IT_SPECIALIST
    assert user.looking_for_role is Role.INFLUENCER
    assert user.has_project is True
    assert user.is_active is True

    project = await ProjectRepository(session).get_by_user(user.tg_id)
    assert project is not None
    assert project.name == PROJECT.name
    assert project.description == PROJECT.description
    assert project.link == PROJECT.link


async def test_complete_updates_existing_project_in_place(
    session: AsyncSession,
    user_factory: UserFactory,
    project_factory: ProjectFactory,
) -> None:
    user = await user_factory(has_project=True)
    existing = await project_factory(user, name="Old name")

    await OnboardingService(session).complete(
        user,
        name="Alice",
        photo_file_id="photo-file-id",
        bio="Bio",
        role=Role.IT_SPECIALIST,
        has_project=True,
        looking_for_role=Role.INFLUENCER,
        project=PROJECT,
    )

    project = await ProjectRepository(session).get_by_user(user.tg_id)
    assert project is not None
    assert project.id == existing.id
    assert project.name == PROJECT.name


async def test_complete_without_project_removes_existing_project(
    session: AsyncSession,
    user_factory: UserFactory,
    project_factory: ProjectFactory,
) -> None:
    user = await user_factory(has_project=True)
    await project_factory(user)

    await OnboardingService(session).complete(
        user,
        name="Alice",
        photo_file_id="photo-file-id",
        bio="Bio",
        role=Role.IT_SPECIALIST,
        has_project=False,
        looking_for_role=Role.INFLUENCER,
        project=None,
    )

    assert user.has_project is False
    assert await ProjectRepository(session).get_by_user(user.tg_id) is None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("example.com", "https://example.com"),
        ("  https://example.com/path  ", "https://example.com/path"),
        ("http://localhost:8000", "http://localhost:8000"),
        ("localhost:8000", "https://localhost:8000"),
        ("", None),
        ("   ", None),
        ("not a url", None),
        ("ftp://example.com", None),
        ("https://", None),
        ("https://nodot", None),
    ],
)
def test_normalize_url(raw: str, expected: str | None) -> None:
    assert normalize_url(raw) == expected
