from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from it_matcher.i18n import Translator
from it_matcher.keyboards.callbacks import MatchesNavCallback


def matches_keyboard(
    translator: Translator,
    *,
    index: int,
    total: int,
    username: str | None,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if username:
        clean_username = username.strip().lstrip("@")
        if clean_username:
            rows.append(
                [
                    InlineKeyboardButton(
                        text=translator("matches.open_chat"),
                        url=f"https://t.me/{clean_username}",
                    ),
                ],
            )

    navigation: list[InlineKeyboardButton] = []
    if index > 0:
        navigation.append(
            InlineKeyboardButton(
                text=translator("matches.prev"),
                callback_data=MatchesNavCallback(
                    action="prev",
                    index=index - 1,
                ).pack(),
            ),
        )
    if index < total - 1:
        navigation.append(
            InlineKeyboardButton(
                text=translator("matches.next"),
                callback_data=MatchesNavCallback(
                    action="next",
                    index=index + 1,
                ).pack(),
            ),
        )
    if navigation:
        rows.append(navigation)

    return InlineKeyboardMarkup(inline_keyboard=rows)
