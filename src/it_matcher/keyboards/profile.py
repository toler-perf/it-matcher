from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from it_matcher.db.models import User
from it_matcher.i18n import Translator
from it_matcher.keyboards.callbacks import ProfileCallback


def profile_keyboard(translator: Translator, user: User) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=translator("profile.edit"),
        callback_data=ProfileCallback(action="edit"),
    )
    toggle_key = "profile.show" if not user.is_active else "profile.hide"
    builder.button(
        text=translator(toggle_key),
        callback_data=ProfileCallback(action="toggle_active"),
    )
    builder.adjust(1)
    return builder.as_markup()


def edit_menu_keyboard(
    translator: Translator,
    has_project: bool,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=translator("profile.edit.name"),
        callback_data=ProfileCallback(action="edit_name"),
    )
    builder.button(
        text=translator("profile.edit.photo"),
        callback_data=ProfileCallback(action="edit_photo"),
    )
    builder.button(
        text=translator("profile.edit.bio"),
        callback_data=ProfileCallback(action="edit_bio"),
    )
    builder.button(
        text=translator("profile.edit.role"),
        callback_data=ProfileCallback(action="edit_role"),
    )
    builder.button(
        text=translator("profile.edit.looking_for"),
        callback_data=ProfileCallback(action="edit_looking_for"),
    )
    project_key = "profile.edit.project" if has_project else "profile.edit.project_add"
    project_action = "edit_project" if has_project else "project_add"
    builder.button(
        text=translator(project_key),
        callback_data=ProfileCallback(action=project_action),
    )
    if has_project:
        builder.button(
            text=translator("profile.edit.project_remove"),
            callback_data=ProfileCallback(action="project_remove"),
        )
    builder.button(
        text=translator("profile.edit.cancel"),
        callback_data=ProfileCallback(action="cancel"),
    )
    builder.adjust(2, 2, 1, 1, 1)
    return builder.as_markup()
