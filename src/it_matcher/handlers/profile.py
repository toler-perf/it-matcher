from html import escape

from aiogram import Router
from aiogram.filters import Command
from aiogram.filters.state import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State
from aiogram.types import CallbackQuery, InaccessibleMessage, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.enums import Role
from it_matcher.db.models import Project, User
from it_matcher.i18n import Translator
from it_matcher.keyboards import (
    FlowCallback,
    MenuActionFilter,
    ProfileCallback,
    RoleCallback,
    edit_menu_keyboard,
    flow_keyboard,
    profile_keyboard,
    role_keyboard,
    with_flow_buttons,
)
from it_matcher.repositories.projects import ProjectRepository
from it_matcher.services import is_onboarded
from it_matcher.states import ProfileStates
from it_matcher.utils import (
    InputValidationError,
    build_profile_caption,
    parse_project_link,
    require_text,
    validation_error_text,
)
from it_matcher.utils.telegram import (
    edit_or_send,
    safe_edit_caption,
    safe_edit_text,
)

router = Router(name="profile")

_PROFILE_STEPS: tuple[State, ...] = (
    ProfileStates.name,
    ProfileStates.photo,
    ProfileStates.bio,
    ProfileStates.role,
    ProfileStates.project_name,
    ProfileStates.project_description,
    ProfileStates.project_link,
)
_STEP_INDEX = {step.state: index for index, step in enumerate(_PROFILE_STEPS)}
_PROJECT_START_INDEX = 4


async def _send_profile(
    target: Message | InaccessibleMessage,
    user: User,
    project: Project | None,
    translator: Translator,
) -> None:
    caption = build_profile_caption(user, project, translator)
    markup = profile_keyboard(translator, user)
    if user.photo_file_id:
        await target.answer_photo(
            user.photo_file_id,
            caption=caption,
            reply_markup=markup,
        )
    else:
        await target.answer(caption, reply_markup=markup)


async def _send_profile_from_callback(
    callback: CallbackQuery,
    user: User,
    project: Project | None,
    translator: Translator,
) -> None:
    if callback.message is not None:
        await _send_profile(callback.message, user, project, translator)


async def _update_profile_message(
    callback: CallbackQuery,
    user: User,
    project: Project | None,
    translator: Translator,
) -> None:
    message = callback.message
    if message is None:
        return

    caption = build_profile_caption(user, project, translator)
    markup = profile_keyboard(translator, user)
    if isinstance(message, Message):
        if message.photo:
            updated = await safe_edit_caption(message, caption, markup)
        else:
            updated = await safe_edit_text(message, caption, markup)
        if updated:
            return
    await _send_profile(message, user, project, translator)


async def _render_edit_menu(
    callback: CallbackQuery,
    db_user: User,
    translator: Translator,
    session: AsyncSession,
) -> None:
    project = await ProjectRepository(session).get_by_user(db_user.tg_id)
    await edit_or_send(
        callback,
        translator("profile.edit.title"),
        edit_menu_keyboard(translator, project is not None),
    )


async def _render_profile_prompt(
    event: Message | CallbackQuery,
    state: FSMContext,
    translator: Translator,
    step: str | None,
) -> None:
    data = await state.get_data()
    text: str
    markup: InlineKeyboardMarkup | None = flow_keyboard(translator)

    if step == ProfileStates.name.state:
        text = translator("profile.edit.name_prompt")
    elif step == ProfileStates.photo.state:
        text = translator("profile.edit.photo_prompt")
    elif step == ProfileStates.bio.state:
        text = translator("profile.edit.bio_prompt")
    elif step == ProfileStates.role.state:
        text = translator("profile.edit.role_prompt")
        markup = with_flow_buttons(role_keyboard(translator), translator)
    elif step == ProfileStates.project_name.state:
        text = translator(
            "profile.edit.project_name_prompt",
            current=escape(str(data.get("project_name") or translator("profile.empty"))),
        )
    elif step == ProfileStates.project_description.state:
        text = translator(
            "profile.edit.project_description_prompt",
            current=escape(
                str(data.get("project_description") or translator("profile.empty"))
            ),
        )
    elif step == ProfileStates.project_link.state:
        text = translator(
            "profile.edit.project_link_prompt",
            current=escape(str(data.get("project_link") or translator("profile.empty"))),
        )
    else:
        return

    if isinstance(event, CallbackQuery):
        await edit_or_send(event, text, markup)
    else:
        await event.answer(text, reply_markup=markup)


@router.message(Command("profile"))
@router.message(MenuActionFilter("profile"))
async def show_profile(
    message: Message,
    state: FSMContext,
    translator: Translator,
    db_user: User,
    session: AsyncSession,
) -> None:
    await state.clear()

    if not is_onboarded(db_user):
        await message.answer(translator("profile.not_ready"))
        return

    project = await ProjectRepository(session).get_by_user(db_user.tg_id)
    await _send_profile(message, db_user, project, translator)


@router.callback_query(ProfileCallback.filter())
async def profile_callback(
    callback: CallbackQuery,
    callback_data: ProfileCallback,
    state: FSMContext,
    translator: Translator,
    db_user: User,
    session: AsyncSession,
) -> None:
    action = callback_data.action
    projects = ProjectRepository(session)

    if action == "edit":
        await _render_edit_menu(callback, db_user, translator, session)
    elif action == "toggle_active":
        db_user.is_active = not db_user.is_active
        project = await projects.get_by_user(db_user.tg_id)
        await _update_profile_message(callback, db_user, project, translator)
    elif action == "cancel":
        await state.clear()
        project = await projects.get_by_user(db_user.tg_id)
        await _send_profile_from_callback(callback, db_user, project, translator)
    elif action in {"edit_name", "edit_photo", "edit_bio", "edit_role"}:
        steps = {
            "edit_name": ProfileStates.name,
            "edit_photo": ProfileStates.photo,
            "edit_bio": ProfileStates.bio,
            "edit_role": ProfileStates.role,
        }
        step = steps[action]
        await state.update_data(profile_flow="field")
        await state.set_state(step)
        await _render_profile_prompt(callback, state, translator, step.state)
    elif action in {"edit_project", "project_add"}:
        project = await projects.get_by_user(db_user.tg_id)
        await state.update_data(
            profile_flow="project",
            project_name=project.name if project else "",
            project_description=project.description if project else "",
            project_link=project.link if project else "",
        )
        await state.set_state(ProfileStates.project_name)
        await _render_profile_prompt(
            callback,
            state,
            translator,
            ProfileStates.project_name.state,
        )
    elif action == "project_remove":
        await projects.delete_for_user(db_user.tg_id)
        db_user.has_project = False
        await state.clear()
        await _send_profile_from_callback(callback, db_user, None, translator)

    await callback.answer()


@router.message(ProfileStates.name)
async def edit_name(
    message: Message,
    state: FSMContext,
    translator: Translator,
    db_user: User,
    session: AsyncSession,
) -> None:
    try:
        name = require_text(message.text or "", "name", min_len=1, max_len=100)
    except InputValidationError as exc:
        await message.answer(validation_error_text(translator, exc))
        return

    db_user.name = name
    await state.clear()
    project = await ProjectRepository(session).get_by_user(db_user.tg_id)
    await _send_profile(message, db_user, project, translator)


@router.message(ProfileStates.photo)
async def edit_photo(
    message: Message,
    state: FSMContext,
    translator: Translator,
    db_user: User,
    session: AsyncSession,
) -> None:
    if not message.photo:
        await message.answer(translator("onboarding.photo.invalid"))
        return

    db_user.photo_file_id = message.photo[-1].file_id
    await state.clear()
    project = await ProjectRepository(session).get_by_user(db_user.tg_id)
    await _send_profile(message, db_user, project, translator)


@router.message(ProfileStates.bio)
async def edit_bio(
    message: Message,
    state: FSMContext,
    translator: Translator,
    db_user: User,
    session: AsyncSession,
) -> None:
    try:
        bio = require_text(message.text or "", "bio", min_len=1, max_len=500)
    except InputValidationError as exc:
        await message.answer(validation_error_text(translator, exc))
        return

    db_user.bio = bio
    await state.clear()
    project = await ProjectRepository(session).get_by_user(db_user.tg_id)
    await _send_profile(message, db_user, project, translator)


@router.callback_query(RoleCallback.filter(), ProfileStates.role)
async def edit_role(
    callback: CallbackQuery,
    callback_data: RoleCallback,
    state: FSMContext,
    translator: Translator,
    db_user: User,
    session: AsyncSession,
) -> None:
    try:
        role = Role(callback_data.value)
    except ValueError:
        await callback.answer()
        return

    db_user.role = role
    await state.clear()
    project = await ProjectRepository(session).get_by_user(db_user.tg_id)
    await _send_profile_from_callback(callback, db_user, project, translator)
    await callback.answer()


@router.message(ProfileStates.project_name)
async def edit_project_name(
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
    await state.set_state(ProfileStates.project_description)
    await _render_profile_prompt(
        message,
        state,
        translator,
        ProfileStates.project_description.state,
    )


@router.message(ProfileStates.project_description)
async def edit_project_description(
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
    await state.set_state(ProfileStates.project_link)
    await _render_profile_prompt(
        message,
        state,
        translator,
        ProfileStates.project_link.state,
    )


@router.message(ProfileStates.project_link)
async def edit_project_link(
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

    data = await state.get_data()
    projects = ProjectRepository(session)
    try:
        name = require_text(
            str(data["project_name"]),
            "project_name",
            min_len=1,
            max_len=255,
        )
        description = require_text(
            str(data["project_description"]),
            "project_description",
            min_len=1,
            max_len=1000,
        )
    except (KeyError, InputValidationError):
        await state.clear()
        await message.answer(translator("common.errors.incomplete_state"))
        project = await projects.get_by_user(db_user.tg_id)
        await _send_profile(message, db_user, project, translator)
        return

    await projects.upsert(
        user_id=db_user.tg_id,
        name=name,
        description=description,
        link=link,
    )
    db_user.has_project = True
    await state.clear()

    project = await projects.get_by_user(db_user.tg_id)
    await _send_profile(message, db_user, project, translator)


@router.callback_query(FlowCallback.filter(), StateFilter(*_PROFILE_STEPS))
async def handle_profile_flow(
    callback: CallbackQuery,
    callback_data: FlowCallback,
    state: FSMContext,
    translator: Translator,
    db_user: User,
    session: AsyncSession,
) -> None:
    if callback_data.action == "cancel":
        await state.clear()
        project = await ProjectRepository(session).get_by_user(db_user.tg_id)
        await _send_profile_from_callback(callback, db_user, project, translator)
        await callback.answer()
        return

    current = await state.get_state() or ""
    index = _STEP_INDEX.get(current)
    data = await state.get_data()
    if index is not None and data.get("profile_flow") == "project":
        if index > _PROJECT_START_INDEX:
            previous = _PROFILE_STEPS[index - 1]
            await state.set_state(previous)
            await _render_profile_prompt(callback, state, translator, previous.state)
            await callback.answer()
            return

    await state.clear()
    await _render_edit_menu(callback, db_user, translator, session)
    await callback.answer()
