from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from it_matcher.db.enums import Language, Role
from it_matcher.db.models import User
from it_matcher.handlers.onboarding import _complete_onboarding, handle_onboarding_flow
from it_matcher.handlers.profile import edit_project_link, handle_profile_flow
from it_matcher.i18n import get_translator
from it_matcher.keyboards import (
    FlowCallback,
    flow_keyboard,
    language_keyboard,
    role_keyboard,
    with_flow_buttons,
)
from it_matcher.repositories.projects import ProjectRepository
from it_matcher.services import OnboardingService
from it_matcher.states import OnboardingStates, ProfileStates

TRANSLATOR = get_translator(Language.RU)


@pytest.fixture(autouse=True)
def _no_project_lookup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ProjectRepository, "get_by_user", AsyncMock(return_value=None))


def _make_state(current: str | None, data: dict | None = None) -> AsyncMock:
    state = AsyncMock(spec=FSMContext)
    state.get_state.return_value = current
    state.get_data.return_value = data or {}
    return state


def _make_callback() -> AsyncMock:
    callback = AsyncMock(spec=CallbackQuery)
    message = AsyncMock(spec=Message)
    message.edit_text = AsyncMock(return_value=True)
    message.edit_caption = AsyncMock(return_value=True)
    message.answer = AsyncMock()
    message.answer_photo = AsyncMock()
    callback.message = message
    callback.bot = None
    callback.from_user = SimpleNamespace(id=1000)
    callback.answer = AsyncMock()
    return callback


def _make_message() -> AsyncMock:
    message = AsyncMock(spec=Message)
    message.answer = AsyncMock()
    message.answer_photo = AsyncMock()
    return message


def _make_user() -> User:
    return User(
        tg_id=1000,
        username="tester",
        name="Tester",
        language_code=Language.RU,
        role=Role.IT_SPECIALIST,
        looking_for_role=None,
        has_project=True,
        bio="Bio",
        photo_file_id="photo-file-id",
        is_active=True,
    )


def test_flow_keyboard_has_back_and_cancel() -> None:
    markup = flow_keyboard(TRANSLATOR)

    assert [button.callback_data for row in markup.inline_keyboard for button in row] == [
        "flow:back",
        "flow:cancel",
    ]


def test_first_step_keyboard_has_no_back() -> None:
    markup = with_flow_buttons(language_keyboard(), TRANSLATOR, back=False)

    callbacks = [button.callback_data for row in markup.inline_keyboard for button in row]
    assert "flow:back" not in callbacks
    assert callbacks.count("flow:cancel") == 1


def test_with_flow_buttons_preserves_original_layout() -> None:
    markup = with_flow_buttons(role_keyboard(TRANSLATOR), TRANSLATOR)

    assert len(markup.inline_keyboard[0]) == 2
    assert markup.inline_keyboard[-2][0].callback_data == "flow:back"
    assert markup.inline_keyboard[-1][0].callback_data == "flow:cancel"


@pytest.mark.parametrize(
    ("current", "expected"),
    [
        (OnboardingStates.name.state, OnboardingStates.language),
        (OnboardingStates.role.state, OnboardingStates.bio),
        (OnboardingStates.has_project.state, OnboardingStates.role),
        (OnboardingStates.project_description.state, OnboardingStates.project_name),
        (OnboardingStates.project_link.state, OnboardingStates.project_description),
    ],
)
async def test_onboarding_back_moves_to_previous_step(current, expected) -> None:
    state = _make_state(current)
    callback = _make_callback()

    await handle_onboarding_flow(
        callback,
        FlowCallback(action="back"),
        state,
        TRANSLATOR,
        _make_user(),
    )

    state.set_state.assert_awaited_once_with(expected)
    state.clear.assert_not_awaited()
    callback.answer.assert_awaited_once()


async def test_onboarding_back_on_first_step_is_noop() -> None:
    state = _make_state(OnboardingStates.language.state)
    callback = _make_callback()

    await handle_onboarding_flow(
        callback,
        FlowCallback(action="back"),
        state,
        TRANSLATOR,
        _make_user(),
    )

    state.set_state.assert_not_awaited()
    state.clear.assert_not_awaited()


async def test_onboarding_cancel_clears_state() -> None:
    state = _make_state(OnboardingStates.bio.state)
    callback = _make_callback()

    await handle_onboarding_flow(
        callback,
        FlowCallback(action="cancel"),
        state,
        TRANSLATOR,
        _make_user(),
    )

    state.clear.assert_awaited_once()
    state.set_state.assert_not_awaited()


@pytest.mark.parametrize(
    ("current", "expected"),
    [
        (ProfileStates.project_link.state, ProfileStates.project_description),
        (ProfileStates.project_description.state, ProfileStates.project_name),
    ],
)
async def test_profile_project_back_moves_to_previous_step(current, expected) -> None:
    state = _make_state(current, {"profile_flow": "project"})
    callback = _make_callback()

    await handle_profile_flow(
        callback,
        FlowCallback(action="back"),
        state,
        TRANSLATOR,
        _make_user(),
        AsyncMock(),
    )

    state.set_state.assert_awaited_once_with(expected)
    state.clear.assert_not_awaited()


@pytest.mark.parametrize(
    ("current", "flow"),
    [
        (ProfileStates.project_name.state, "project"),
        (ProfileStates.bio.state, "field"),
        (ProfileStates.role.state, "field"),
    ],
)
async def test_profile_back_returns_to_edit_menu(current, flow) -> None:
    state = _make_state(current, {"profile_flow": flow})
    callback = _make_callback()

    await handle_profile_flow(
        callback,
        FlowCallback(action="back"),
        state,
        TRANSLATOR,
        _make_user(),
        AsyncMock(),
    )

    state.clear.assert_awaited_once()
    state.set_state.assert_not_awaited()
    callback.answer.assert_awaited_once()


async def test_profile_cancel_clears_state() -> None:
    state = _make_state(ProfileStates.role.state, {"profile_flow": "field"})
    callback = _make_callback()

    await handle_profile_flow(
        callback,
        FlowCallback(action="cancel"),
        state,
        TRANSLATOR,
        _make_user(),
        AsyncMock(),
    )

    state.clear.assert_awaited_once()
    state.set_state.assert_not_awaited()


async def test_onboarding_completion_with_lost_project_data_cancels_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    complete = AsyncMock()
    monkeypatch.setattr(OnboardingService, "complete", complete)
    state = _make_state(
        OnboardingStates.project_link.state,
        {
            "name": "Tester",
            "photo_file_id": "photo-file-id",
            "bio": "Bio",
            "role": Role.IT_SPECIALIST.value,
            "has_project": True,
            "project_name": "Project",
            "project_description": "Description",
        },
    )
    message = _make_message()

    await _complete_onboarding(
        message,
        state,
        TRANSLATOR,
        _make_user(),
        AsyncMock(),
    )

    complete.assert_not_awaited()
    state.clear.assert_awaited_once()
    assert message.answer.await_args is not None
    assert message.answer.await_args.args[0] == TRANSLATOR("common.commands.cancelled")


async def test_profile_link_edit_with_lost_project_data_cancels_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    upsert = AsyncMock()
    monkeypatch.setattr(ProjectRepository, "upsert", upsert)
    state = _make_state(
        ProfileStates.project_link.state,
        {"project_link": "https://example.com"},
    )
    message = _make_message()
    message.text = "https://example.org"

    await edit_project_link(
        message,
        state,
        TRANSLATOR,
        _make_user(),
        AsyncMock(),
    )

    upsert.assert_not_awaited()
    state.clear.assert_awaited_once()
    assert message.answer.await_args is not None
    assert message.answer.await_args.args[0] == TRANSLATOR("common.errors.incomplete_state")


async def test_onboarding_prompt_escapes_current_value() -> None:
    state = _make_state(
        OnboardingStates.project_description.state,
        {"project_name": "<script>alert(1)</script>"},
    )
    callback = _make_callback()

    await handle_onboarding_flow(
        callback,
        FlowCallback(action="back"),
        state,
        TRANSLATOR,
        _make_user(),
    )

    assert callback.message.edit_text.await_args is not None
    text = callback.message.edit_text.await_args.args[0]
    assert "<script>" not in text
    assert "&lt;script&gt;" in text


async def test_profile_prompt_escapes_current_value() -> None:
    state = _make_state(
        ProfileStates.project_link.state,
        {
            "profile_flow": "project",
            "project_description": "<script>alert(1)</script>",
        },
    )
    callback = _make_callback()

    await handle_profile_flow(
        callback,
        FlowCallback(action="back"),
        state,
        TRANSLATOR,
        _make_user(),
        AsyncMock(),
    )

    assert callback.message.edit_text.await_args is not None
    text = callback.message.edit_text.await_args.args[0]
    assert "<script>" not in text
    assert "&lt;script&gt;" in text
