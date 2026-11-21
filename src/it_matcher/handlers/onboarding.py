from html import escape

from aiogram import Router
from aiogram.filters.state import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.enums import Language, Role
from it_matcher.db.models import User
from it_matcher.i18n import Translator, get_translator
from it_matcher.keyboards import (
    FlowCallback,
    HasProjectCallback,
    LanguageCallback,
    RoleCallback,
    flow_keyboard,
    has_project_keyboard,
    language_keyboard,
    main_menu_keyboard,
    role_keyboard,
    with_flow_buttons,
)
from it_matcher.services import OnboardingService, ProjectData
from it_matcher.states import OnboardingStates
from it_matcher.utils import (
    InputValidationError,
    parse_project_link,
    require_text,
    validation_error_text,
)
from it_matcher.utils.telegram import edit_or_send, safe_send_message

router = Router(name="onboarding")

_ONBOARDING_STEPS: tuple[State, ...] = (
    OnboardingStates.language,
    OnboardingStates.name,
    OnboardingStates.photo,
    OnboardingStates.bio,
    OnboardingStates.role,
    OnboardingStates.has_project,
    OnboardingStates.project_name,
    OnboardingStates.project_description,
    OnboardingStates.project_link,
)
_STEP_INDEX = {step.state: index for index, step in enumerate(_ONBOARDING_STEPS)}


async def _send_cancelled(
    event: Message | CallbackQuery,
    state: FSMContext,
    translator: Translator,
    db_user: User,
) -> None:
    await state.clear()
    text = translator("common.commands.cancelled")
    if isinstance(event, CallbackQuery):
        await edit_or_send(event, text)
        if event.bot is not None:
            await safe_send_message(
                event.bot,
                db_user.tg_id,
                translator("menu.title"),
                main_menu_keyboard(translator),
            )
        await event.answer()
        return

    await event.answer(text, reply_markup=main_menu_keyboard(translator))


async def _complete_onboarding(
    event: Message | CallbackQuery,
    state: FSMContext,
    translator: Translator,
    db_user: User,
    session: AsyncSession,
) -> None:
    data = await state.get_data()
    required = ("name", "photo_file_id", "bio", "role", "has_project")
    project_keys = ("project_name", "project_description", "project_link")
    has_project = bool(data.get("has_project"))

    if any(key not in data for key in required) or (
        has_project and any(key not in data for key in project_keys)
    ):
        await _send_cancelled(event, state, translator, db_user)
        return

    try:
        name = require_text(str(data["name"]), "name", min_len=1, max_len=100)
        photo_file_id = str(data["photo_file_id"])
        bio = require_text(str(data["bio"]), "bio", min_len=1, max_len=500)
        role = Role(str(data["role"]))
        project: ProjectData | None = None
        if has_project:
            project = ProjectData(
                name=require_text(
                    str(data["project_name"]),
                    "project_name",
                    min_len=1,
                    max_len=255,
                ),
                description=require_text(
                    str(data["project_description"]),
                    "project_description",
                    min_len=1,
                    max_len=1000,
                ),
                link=parse_project_link(str(data["project_link"])),
            )
    except (InputValidationError, ValueError):
        await _send_cancelled(event, state, translator, db_user)
        return

    await OnboardingService(session).complete(
        db_user,
        name=name,
        photo_file_id=photo_file_id,
        bio=bio,
        role=role,
        has_project=has_project,
        project=project,
    )

    await state.clear()
    if isinstance(event, CallbackQuery):
        await edit_or_send(event, translator("onboarding.completed"))
        if event.bot is not None:
            await safe_send_message(
                event.bot,
                db_user.tg_id,
                translator("menu.title"),
                main_menu_keyboard(translator),
            )
        await event.answer()
        return

    await event.answer(translator("onboarding.completed"))
    await event.answer(
        translator("menu.title"),
        reply_markup=main_menu_keyboard(translator),
    )


async def _render_prompt(
    event: Message | CallbackQuery,
    state: FSMContext,
    translator: Translator,
    step: str | None,
) -> None:
    data = await state.get_data()
    text: str
    markup: InlineKeyboardMarkup | None = None

    if step == OnboardingStates.language.state:
        text = translator("onboarding.language.prompt")
        markup = with_flow_buttons(language_keyboard(), translator, back=False)
    elif step == OnboardingStates.name.state:
        text = translator("onboarding.name.prompt")
        markup = flow_keyboard(translator)
    elif step == OnboardingStates.photo.state:
        text = translator("onboarding.photo.prompt")
        markup = flow_keyboard(translator)
    elif step == OnboardingStates.bio.state:
        text = translator("onboarding.bio.prompt")
        markup = flow_keyboard(translator)
    elif step == OnboardingStates.role.state:
        text = translator("onboarding.role.prompt")
        markup = with_flow_buttons(role_keyboard(translator), translator)
    elif step == OnboardingStates.has_project.state:
        text = translator("onboarding.has_project.prompt")
        markup = with_flow_buttons(has_project_keyboard(translator), translator)
    elif step == OnboardingStates.project_name.state:
        text = translator(
            "onboarding.project.name_prompt_current",
            current=escape(str(data.get("project_name") or translator("profile.empty"))),
        )
        markup = flow_keyboard(translator)
    elif step == OnboardingStates.project_description.state:
        text = translator(
            "onboarding.project.description_prompt_current",
            current=escape(
                str(data.get("project_description") or translator("profile.empty"))
            ),
        )
        markup = flow_keyboard(translator)
    elif step == OnboardingStates.project_link.state:
        text = translator(
            "onboarding.project.link_prompt_current",
            current=escape(str(data.get("project_link") or translator("profile.empty"))),
        )
        markup = flow_keyboard(translator)
    else:
        return

    if isinstance(event, CallbackQuery):
        await edit_or_send(event, text, markup)
    else:
        await event.answer(text, reply_markup=markup)


@router.callback_query(LanguageCallback.filter(), OnboardingStates.language)
async def choose_language(
    callback: CallbackQuery,
    callback_data: LanguageCallback,
    state: FSMContext,
    db_user: User,
) -> None:
    try:
        language = Language(callback_data.code)
    except ValueError:
        await callback.answer()
        return

    db_user.language_code = language
    translator = get_translator(language)

    await state.set_state(OnboardingStates.name)
    await _render_prompt(callback, state, translator, OnboardingStates.name.state)
    await callback.answer()


@router.message(OnboardingStates.name)
async def enter_name(
    message: Message,
    state: FSMContext,
    translator: Translator,
) -> None:
    try:
        name = require_text(message.text or "", "name", min_len=1, max_len=100)
    except InputValidationError as exc:
        await message.answer(validation_error_text(translator, exc))
        return

    await state.update_data(name=name)
    await state.set_state(OnboardingStates.photo)
    await _render_prompt(message, state, translator, OnboardingStates.photo.state)


@router.message(OnboardingStates.photo)
async def enter_photo(
    message: Message,
    state: FSMContext,
    translator: Translator,
) -> None:
    if not message.photo:
        await message.answer(translator("onboarding.photo.invalid"))
        return

    await state.update_data(photo_file_id=message.photo[-1].file_id)
    await state.set_state(OnboardingStates.bio)
    await _render_prompt(message, state, translator, OnboardingStates.bio.state)


@router.message(OnboardingStates.bio)
async def enter_bio(
    message: Message,
    state: FSMContext,
    translator: Translator,
) -> None:
    try:
        bio = require_text(message.text or "", "bio", min_len=1, max_len=500)
    except InputValidationError as exc:
        await message.answer(validation_error_text(translator, exc))
        return

    await state.update_data(bio=bio)
    await state.set_state(OnboardingStates.role)
    await _render_prompt(message, state, translator, OnboardingStates.role.state)


@router.callback_query(RoleCallback.filter(), OnboardingStates.role)
async def choose_role(
    callback: CallbackQuery,
    callback_data: RoleCallback,
    state: FSMContext,
    translator: Translator,
) -> None:
    try:
        role = Role(callback_data.value)
    except ValueError:
        await callback.answer()
        return

    await state.update_data(role=role.value)
    await state.set_state(OnboardingStates.has_project)
    await _render_prompt(callback, state, translator, OnboardingStates.has_project.state)
    await callback.answer()


@router.callback_query(HasProjectCallback.filter(), OnboardingStates.has_project)
async def choose_has_project(
    callback: CallbackQuery,
    callback_data: HasProjectCallback,
    state: FSMContext,
    translator: Translator,
    db_user: User,
    session: AsyncSession,
) -> None:
    has_project = callback_data.value == "yes"
    await state.update_data(has_project=has_project)

    if has_project:
        await state.set_state(OnboardingStates.project_name)
        await _render_prompt(
            callback,
            state,
            translator,
            OnboardingStates.project_name.state,
        )
        await callback.answer()
        return

    await _complete_onboarding(callback, state, translator, db_user, session)


@router.message(OnboardingStates.project_name)
async def enter_project_name(
    message: Message,
    state: FSMContext,
    translator: Translator,
) -> None:
    try:
        name = require_text(message.text or "", "project_name", min_len=1, max_len=255)
    except InputValidationError as exc:
        await message.answer(validation_error_text(translator, exc))
        return

    await state.update_data(project_name=name)
    await state.set_state(OnboardingStates.project_description)
    await _render_prompt(
        message,
        state,
        translator,
        OnboardingStates.project_description.state,
    )


@router.message(OnboardingStates.project_description)
async def enter_project_description(
    message: Message,
    state: FSMContext,
    translator: Translator,
) -> None:
    try:
        description = require_text(
            message.text or "",
            "project_description",
            min_len=1,
            max_len=1000,
        )
    except InputValidationError as exc:
        await message.answer(validation_error_text(translator, exc))
        return

    await state.update_data(project_description=description)
    await state.set_state(OnboardingStates.project_link)
    await _render_prompt(message, state, translator, OnboardingStates.project_link.state)


@router.message(OnboardingStates.project_link)
async def enter_project_link(
    message: Message,
    state: FSMContext,
    translator: Translator,
    db_user: User,
    session: AsyncSession,
) -> None:
    try:
        link = parse_project_link(message.text or "")
    except InputValidationError as exc:
        await message.answer(validation_error_text(translator, exc))
        return

    await state.update_data(project_link=link)
    await _complete_onboarding(message, state, translator, db_user, session)


@router.callback_query(FlowCallback.filter(), StateFilter(*_ONBOARDING_STEPS))
async def handle_onboarding_flow(
    callback: CallbackQuery,
    callback_data: FlowCallback,
    state: FSMContext,
    translator: Translator,
    db_user: User,
) -> None:
    current = await state.get_state() or ""
    if callback_data.action == "cancel":
        await _send_cancelled(callback, state, translator, db_user)
        return

    index = _STEP_INDEX.get(current)
    if index is None or index == 0:
        await callback.answer()
        return

    previous = _ONBOARDING_STEPS[index - 1]
    await state.set_state(previous)
    await _render_prompt(callback, state, translator, previous.state)
    await callback.answer()
