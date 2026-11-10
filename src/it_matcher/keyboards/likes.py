from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from it_matcher.i18n import Translator
from it_matcher.keyboards.callbacks import LikeActionCallback


def incoming_like_keyboard(
    translator: Translator,
    *,
    index: int,
    total: int,
    target_id: int,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=translator("matching.like"),
        callback_data=LikeActionCallback(
            action="like",
            index=index,
            target_id=target_id,
        ),
    )
    builder.button(
        text=translator("matching.dislike"),
        callback_data=LikeActionCallback(
            action="dislike",
            index=index,
            target_id=target_id,
        ),
    )
    if index > 0:
        builder.button(
            text=translator("likes.prev"),
            callback_data=LikeActionCallback(action="prev", index=index - 1),
        )
    if index < total - 1:
        builder.button(
            text=translator("likes.next"),
            callback_data=LikeActionCallback(action="next", index=index + 1),
        )
    builder.adjust(2, 2)
    return builder.as_markup()
