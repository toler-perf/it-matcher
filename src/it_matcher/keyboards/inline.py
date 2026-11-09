from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from it_matcher.db.enums import Language, Role
from it_matcher.i18n import Translator
from it_matcher.keyboards.callbacks import (
    HasProjectCallback,
    LanguageCallback,
    RoleCallback,
)


def language_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text="Русский",
        callback_data=LanguageCallback(code=Language.RU.value),
    )
    builder.button(
        text="English",
        callback_data=LanguageCallback(code=Language.EN.value),
    )
    builder.adjust(2)
    return builder.as_markup()


def role_keyboard(translator: Translator) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=translator("onboarding.role.it_specialist"),
        callback_data=RoleCallback(value=Role.IT_SPECIALIST.value),
    )
    builder.button(
        text=translator("onboarding.role.influencer"),
        callback_data=RoleCallback(value=Role.INFLUENCER.value),
    )
    builder.adjust(2)
    return builder.as_markup()


def has_project_keyboard(translator: Translator) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=translator("onboarding.has_project.yes"),
        callback_data=HasProjectCallback(value="yes"),
    )
    builder.button(
        text=translator("onboarding.has_project.no"),
        callback_data=HasProjectCallback(value="no"),
    )
    builder.adjust(1)
    return builder.as_markup()
