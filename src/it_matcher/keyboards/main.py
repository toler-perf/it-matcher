from aiogram.filters import Filter
from aiogram.types import (
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    TelegramObject,
)

from it_matcher.db.enums import Language
from it_matcher.i18n import Translator, get_translator

_MENU_ACTIONS: dict[str, str] = {
    "menu.search": "search",
    "menu.profile": "profile",
    "menu.likes": "likes",
    "menu.matches": "matches",
}


def main_menu_keyboard(translator: Translator) -> ReplyKeyboardMarkup:
    keyboard = [
        [KeyboardButton(text=translator("menu.search"))],
        [
            KeyboardButton(text=translator("menu.profile")),
            KeyboardButton(text=translator("menu.likes")),
        ],
        [KeyboardButton(text=translator("menu.matches"))],
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def resolve_menu_action(text: str) -> str | None:
    for language in Language:
        translator = get_translator(language)
        for key, action in _MENU_ACTIONS.items():
            if text == translator(key):
                return action
    return None


class MenuActionFilter(Filter):
    def __init__(self, action: str) -> None:
        self._action = action

    async def __call__(self, event: TelegramObject) -> bool:
        if not isinstance(event, Message) or event.text is None:
            return False
        return resolve_menu_action(event.text) == self._action
