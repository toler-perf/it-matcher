from collections.abc import Awaitable, Callable

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.enums import Language, Role
from it_matcher.db.models import Project, User
from it_matcher.i18n import get_translator
from it_matcher.repositories.projects import ProjectRepository
from it_matcher.services import OnboardingService, ProjectData, is_onboarded
from it_matcher.utils import (
    MAX_LINK_LENGTH,
    InputValidationError,
    normalize_url,
    parse_project_link,
    require_text,
    validation_error_text,
)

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
        "has_project",
    ):
        incomplete = await user_factory(**{field: None})
        assert is_onboarded(incomplete) is False


async def test_is_onboarded_does_not_require_looking_for_role(
    user_factory: UserFactory,
) -> None:
    user = await user_factory(looking_for_role=None)

    assert is_onboarded(user) is True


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
        project=PROJECT,
    )

    assert user.name == "Alice"
    assert user.photo_file_id == "photo-file-id"
    assert user.bio == "Backend developer looking for a project"
    assert user.role is Role.IT_SPECIALIST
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
        ("https://..", None),
        ("https://.com", None),
        ("https://example..com", None),
        ("https://a.", None),
        ("https://-example.com", None),
        ("https://example.com:notaport", None),
        ("https://example.com/a b", None),
        ("https://" + "a" * (MAX_LINK_LENGTH + 1) + ".com", None),
    ],
)
def test_normalize_url(raw: str, expected: str | None) -> None:
    assert normalize_url(raw) == expected


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        ("", "empty"),
        ("https://example.com/a b", "whitespace"),
        ("ftp://example.com", "bad_scheme"),
        ("https://", "missing_host"),
        ("https://example..com", "bad_host"),
        ("https://[::1", "bad_host"),
        ("https://example.com:notaport", "bad_host"),
        ("https://" + "a" * (MAX_LINK_LENGTH + 1) + ".com", "too_long"),
    ],
)
def test_parse_project_link_reports_reason(raw: str, reason: str) -> None:
    with pytest.raises(InputValidationError) as exc_info:
        parse_project_link(raw)

    assert exc_info.value.field == "project_link"
    assert exc_info.value.reason == reason


def test_parse_project_link_accepts_exact_limit() -> None:
    link = "https://example.com/" + "a" * (MAX_LINK_LENGTH - len("https://example.com/"))

    assert parse_project_link(link) == link


@pytest.mark.parametrize(
    ("raw", "field", "max_len", "reason"),
    [
        ("", "name", 100, "empty"),
        ("x" * 101, "name", 100, "too_long"),
        ("y" * 501, "bio", 500, "too_long"),
    ],
)
def test_require_text_reports_reason(
    raw: str,
    field: str,
    max_len: int,
    reason: str,
) -> None:
    with pytest.raises(InputValidationError) as exc_info:
        require_text(raw, field, min_len=1, max_len=max_len)

    assert exc_info.value.field == field
    assert exc_info.value.reason == reason
    assert exc_info.value.limit == (None if reason == "empty" else max_len)


def test_validation_error_text_is_localized() -> None:
    error = InputValidationError("project_link", "bad_host")
    translator = get_translator(Language.RU)

    text = validation_error_text(translator, error)

    assert "Некорректное доменное имя." in text
    assert "Введите корректную ссылку" in text
