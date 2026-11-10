from it_matcher.db.enums import Language, Role
from it_matcher.db.models import Project, User
from it_matcher.i18n import get_translator
from it_matcher.repositories.matching import CandidateView
from it_matcher.utils.card import build_card_caption
from it_matcher.utils.profile_text import MAX_CAPTION_LENGTH, build_profile_caption

TRANSLATOR = get_translator(Language.RU)


def _user(**overrides: object) -> User:
    values: dict[str, object] = {
        "tg_id": 1,
        "username": "alice",
        "name": "Alice",
        "role": Role.IT_SPECIALIST,
        "looking_for_role": Role.INFLUENCER,
        "has_project": False,
        "bio": "Backend developer",
        "photo_file_id": "photo-file-id",
        "is_active": True,
    }
    values.update(overrides)
    return User(**values)


def _project(user: User) -> Project:
    return Project(
        user_id=user.tg_id,
        name="Project",
        description="Description",
        link="https://example.com",
    )


def test_profile_caption_hides_username_by_default() -> None:
    caption = build_profile_caption(_user(), None, TRANSLATOR)

    assert "Alice" in caption
    assert "@alice" not in caption


def test_profile_caption_can_show_username() -> None:
    caption = build_profile_caption(
        _user(),
        None,
        TRANSLATOR,
        show_username=True,
    )

    assert "@alice" in caption


def test_card_caption_hides_username_unless_requested() -> None:
    user = _user()
    candidate = CandidateView(user=user, project=None)

    assert "@alice" not in build_card_caption(candidate, TRANSLATOR)
    assert "@alice" in build_card_caption(candidate, TRANSLATOR, show_username=True)


def test_caption_respects_telegram_limit() -> None:
    user = _user(bio="x" * 500, name="n" * 100)
    project = _project(user)

    caption = build_profile_caption(user, project, TRANSLATOR, show_username=True)

    assert len(caption) <= MAX_CAPTION_LENGTH
