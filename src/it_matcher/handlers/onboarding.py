from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.enums import Language, Role
from it_matcher.db.models import User
from it_matcher.i18n import Translator, get_translator
from it_matcher.keyboards import (
    HasProjectCallback,
    LanguageCallback,
    RoleCallback,
    has_project_keyboard,
    main_menu_keyboard,
    role_keyboard,
)
from it_matcher.services import OnboardingService, ProjectData
from it_matcher.states import OnboardingStates
from it_matcher.utils import normalize_url

router = Router(name="onboarding")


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
    await _edit_message(callback, translator("onboarding.name.prompt"))
    await callback.answer()


@router.message(OnboardingStates.name)
async def enter_name(
    message: Message,
    state: FSMContext,
    translator: Translator,
) -> None:
    name = (message.text or "").strip()
    if not 1 <= len(name) <= 100:
        await message.answer(translator("onboarding.name.invalid"))
        return

    await state.update_data(name=name)
    await state.set_state(OnboardingStates.photo)
    await message.answer(translator("onboarding.photo.prompt"))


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
    await message.answer(translator("onboarding.bio.prompt"))


@router.message(OnboardingStates.bio)
async def enter_bio(
    message: Message,
    state: FSMContext,
    translator: Translator,
) -> None:
    bio = (message.text or "").strip()
    if not 1 <= len(bio) <= 500:
        await message.answer(translator("onboarding.bio.invalid"))
        return

    await state.update_data(bio=bio)
    await state.set_state(OnboardingStates.role)
    await message.answer(
        translator("onboarding.role.prompt"),
        reply_markup=role_keyboard(translator),
    )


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
    await _edit_message(
        callback,
        translator("onboarding.has_project.prompt"),
        has_project_keyboard(translator),
    )
    await callback.answer()


@router.callback_query(HasProjectCallback.filter(), OnboardingStates.has_project)
async def choose_has_project(
    callback: CallbackQuery,
    callback_data: HasProjectCallback,
    state: FSMContext,
    translator: Translator,
) -> None:
    has_project = callback_data.value == "yes"
    await state.update_data(has_project=has_project)

    if has_project:
        await state.set_state(OnboardingStates.project_name)
        await _edit_message(callback, translator("onboarding.project.name.prompt"))
    else:
        await state.set_state(OnboardingStates.looking_for_role)
        await _edit_message(
            callback,
            translator("onboarding.looking_for.prompt"),
            role_keyboard(translator),
        )

    await callback.answer()


@router.message(OnboardingStates.project_name)
async def enter_project_name(
    message: Message,
    state: FSMContext,
    translator: Translator,
) -> None:
    name = (message.text or "").strip()
    if not 1 <= len(name) <= 255:
        await message.answer(translator("onboarding.project.name.invalid"))
        return

    await state.update_data(project_name=name)
    await state.set_state(OnboardingStates.project_description)
    await message.answer(translator("onboarding.project.description.prompt"))


@router.message(OnboardingStates.project_description)
async def enter_project_description(
    message: Message,
    state: FSMContext,
    translator: Translator,
) -> None:
    description = (message.text or "").strip()
    if not 1 <= len(description) <= 1000:
        await message.answer(translator("onboarding.project.description.invalid"))
        return

    await state.update_data(project_description=description)
    await state.set_state(OnboardingStates.project_link)
    await message.answer(translator("onboarding.project.link.prompt"))


@router.message(OnboardingStates.project_link)
async def enter_project_link(
    message: Message,
    state: FSMContext,
    translator: Translator,
) -> None:
    link = normalize_url(message.text or "")
    if link is None:
        await message.answer(translator("onboarding.project.link.invalid"))
        return

    await state.update_data(project_link=link)
    await state.set_state(OnboardingStates.looking_for_role)
    await message.answer(
        translator("onboarding.looking_for.prompt"),
        reply_markup=role_keyboard(translator),
    )


@router.callback_query(RoleCallback.filter(), OnboardingStates.looking_for_role)
async def choose_looking_for_role(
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

    data = await state.get_data()
    required = ("name", "photo_file_id", "bio", "role", "has_project")
    if any(key not in data for key in required):
        await state.clear()
        await _edit_message(callback, translator("common.commands.cancelled"))
        await callback.answer()
        return

    project: ProjectData | None = None
    if data["has_project"]:
        project = ProjectData(
            name=str(data["project_name"]),
            description=str(data["project_description"]),
            link=str(data["project_link"]),
        )

    service = OnboardingService(session)
    await service.complete(
        db_user,
        name=str(data["name"]),
        photo_file_id=str(data["photo_file_id"]),
        bio=str(data["bio"]),
        role=Role(str(data["role"])),
        has_project=bool(data["has_project"]),
        looking_for_role=looking_for_role,
        project=project,
    )

    await state.clear()
    await _edit_message(callback, translator("onboarding.completed"))

    if callback.bot is not None:
        await callback.bot.send_message(
            callback.from_user.id,
            translator("menu.title"),
            reply_markup=main_menu_keyboard(translator),
        )

    await callback.answer()
