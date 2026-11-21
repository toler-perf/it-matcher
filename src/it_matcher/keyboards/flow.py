from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from it_matcher.i18n import Translator
from it_matcher.keyboards.callbacks import FlowCallback


def flow_keyboard(translator: Translator, *, back: bool = True) -> InlineKeyboardMarkup:
    """Кнопки «Назад/Отмена» для шага FSM без собственной клавиатуры."""
    builder = InlineKeyboardBuilder()
    if back:
        builder.button(
            text=translator("common.nav.back"),
            callback_data=FlowCallback(action="back"),
        )
    builder.button(
        text=translator("common.nav.cancel"),
        callback_data=FlowCallback(action="cancel"),
    )
    builder.adjust(2 if back else 1)
    return builder.as_markup()


def with_flow_buttons(
    markup: InlineKeyboardMarkup,
    translator: Translator,
    *,
    back: bool = True,
) -> InlineKeyboardMarkup:
    """Добавить кнопки FSM-навигации, сохранив раскладку исходной клавиатуры."""
    rows = [list(row) for row in markup.inline_keyboard]
    if back:
        rows.append(
            [
                InlineKeyboardButton(
                    text=translator("common.nav.back"),
                    callback_data=FlowCallback(action="back").pack(),
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text=translator("common.nav.cancel"),
                callback_data=FlowCallback(action="cancel").pack(),
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)
