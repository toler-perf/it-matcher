from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from it_matcher.i18n import Translator
from it_matcher.keyboards.callbacks import MatchReactionCallback


def reaction_keyboard(translator: Translator, target_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=translator("matching.like"),
        callback_data=MatchReactionCallback(action="like", target_id=target_id),
    )
    builder.button(
        text=translator("matching.dislike"),
        callback_data=MatchReactionCallback(action="dislike", target_id=target_id),
    )
    builder.adjust(2)
    return builder.as_markup()
