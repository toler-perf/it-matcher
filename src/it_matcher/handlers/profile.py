from html import escape

from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InaccessibleMessage,
    InlineKeyboardMarkup,
    Message,
)
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.enums import Role
from it_matcher.db.models import Project, User
from it_matcher.i18n import Translator
from it_matcher.keyboards import (
    MenuActionFilter,
    ProfileCallback,
    RoleCallback,
    edit_menu_keyboard,
    profile_keyboard,
    role_keyboard,
)
from it_matcher.repositories.projects import ProjectRepository
from it_matcher.services import is_onboarded
from it_matcher.states import ProfileStates
from it_matcher.utils import normalize_url

router = Router(name="profile")


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def build_profile_caption(
    user: User,
    project: Project | None,
    translator: Translator,
) -> str:
    role = (
        translator(f"onboarding.role.{user.role.value}")
        if user.role
        else translator("profile.empty")
    )
    looking_for = (
        translator(f"onboarding.role.{user.looking_for_role.value}")
        if user.looking_for_role
        else translator("profile.empty")
    )
    visibility = (
        translator("profile.visibility.active")
        if user.is_active
        else translator("profile.visibility.inactive")
    )

    lines = [f"<b>{escape(_truncate(user.name or '', 100))}</b>"]
    if user.username:
        lines.append(f"@{escape(_truncate(user.username, 64))}")
    lines.extend(
        [
            f"{translator('profile.role')}: {role}",
            f"{translator('profile.looking_for')}: {looking_for}",
            f"{translator('profile.visibility')}: {visibility}",
            "",
            f"<b>{translator('profile.bio')}</b>",
            escape(_truncate(user.bio or "", 250)),
        ]
    )
    if project is not None:
        lines.extend(
            [
                "",
                f"<b>{translator('profile.project')}</b>",
                escape(_truncate(project.name, 80)),
                escape(_truncate(project.description, 150)),
                (f"{translator('profile.project.link')}: {escape(_truncate(project.link, 100))}"),
            ]
        )
    return "\n".join(lines)


async def _edit_message(
    callback: CallbackQuery,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    if isinstance(callback.message, Message):
        await callback.message.edit_text(text, reply_markup=reply_markup)
    elif callback.bot is not None:
        await callback.bot.send_message(
            callback.from_user.id,
            text,
            reply_markup=reply_markup,
        )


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
            await message.edit_caption(caption=caption, reply_markup=markup)
        else:
            await message.edit_text(caption, reply_markup=markup)
    else:
        await _send_profile(message, user, project, translator)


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
        project = await projects.get_by_user(db_user.tg_id)
        await _edit_message(
            callback,
            translator("profile.edit.title"),
            edit_menu_keyboard(translator, project is not None),
        )
    elif action == "toggle_active":
        db_user.is_active = not db_user.is_active
        project = await projects.get_by_user(db_user.tg_id)
        await _update_profile_message(callback, db_user, project, translator)
    elif action == "cancel":
        await state.clear()
        project = await projects.get_by_user(db_user.tg_id)
        await _send_profile_from_callback(callback, db_user, project, translator)
    elif action == "edit_name":
        await state.set_state(ProfileStates.name)
        await _edit_message(callback, translator("profile.edit.name_prompt"))
    elif action == "edit_photo":
        await state.set_state(ProfileStates.photo)
        await _edit_message(callback, translator("profile.edit.photo_prompt"))
    elif action == "edit_bio":
        await state.set_state(ProfileStates.bio)
        await _edit_message(callback, translator("profile.edit.bio_prompt"))
    elif action == "edit_role":
        await state.set_state(ProfileStates.role)
        await _edit_message(
            callback,
            translator("profile.edit.role_prompt"),
            role_keyboard(translator),
        )
    elif action == "edit_looking_for":
        await state.set_state(ProfileStates.looking_for_role)
        await _edit_message(
            callback,
            translator("profile.edit.looking_for_prompt"),
            role_keyboard(translator),
        )
    elif action in {"edit_project", "project_add"}:
        project = await projects.get_by_user(db_user.tg_id)
        await state.update_data(
            project_name=project.name if project else "",
            project_description=project.description if project else "",
            project_link=project.link if project else "",
        )
        await state.set_state(ProfileStates.project_name)
        current = project.name if project else translator("profile.empty")
        await _edit_message(
            callback,
            translator("profile.edit.project_name_prompt", current=current),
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
    name = (message.text or "").strip()
    if not 1 <= len(name) <= 100:
        await message.answer(translator("onboarding.name.invalid"))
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
    bio = (message.text or "").strip()
    if not 1 <= len(bio) <= 500:
        await message.answer(translator("onboarding.bio.invalid"))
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


@router.callback_query(RoleCallback.filter(), ProfileStates.looking_for_role)
async def edit_looking_for_role(
    callback: CallbackQuery,
    callback_data: RoleCallback,
    state: FSMContext,
    translator: Translator,
    db_user: User,
    session: AsyncSession,
) -> None:
    try:
        looking_for_role = Role(callback_data.value)
    except ValueError:
        await callback.answer()
        return

    db_user.looking_for_role = looking_for_role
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
    name = (message.text or "").strip()
    if not 1 <= len(name) <= 255:
        await message.answer(translator("onboarding.project.name.invalid"))
        return

    await state.update_data(project_name=name)
    data = await state.get_data()
    current = str(data.get("project_description") or translator("profile.empty"))
    await state.set_state(ProfileStates.project_description)
    await message.answer(
        translator("profile.edit.project_description_prompt", current=current),
    )


@router.message(ProfileStates.project_description)
async def edit_project_description(
    message: Message,
    state: FSMContext,
    translator: Translator,
) -> None:
    description = (message.text or "").strip()
    if not 1 <= len(description) <= 1000:
        await message.answer(translator("onboarding.project.description.invalid"))
        return

    await state.update_data(project_description=description)
    data = await state.get_data()
    current = str(data.get("project_link") or translator("profile.empty"))
    await state.set_state(ProfileStates.project_link)
    await message.answer(
        translator("profile.edit.project_link_prompt", current=current),
    )


@router.message(ProfileStates.project_link)
async def edit_project_link(
    message: Message,
    state: FSMContext,
    translator: Translator,
    db_user: User,
    session: AsyncSession,
) -> None:
    link = normalize_url(message.text or "")
    if link is None:
        await message.answer(translator("onboarding.project.link.invalid"))
        return

    data = await state.get_data()
    projects = ProjectRepository(session)
    await projects.upsert(
        user_id=db_user.tg_id,
        name=str(data["project_name"]),
        description=str(data["project_description"]),
        link=link,
    )
    db_user.has_project = True
    await state.clear()

    project = await projects.get_by_user(db_user.tg_id)
    await _send_profile(message, db_user, project, translator)
