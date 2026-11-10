import logging

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardMarkup, Message

from it_matcher.i18n import Translator
from it_matcher.repositories.matching import CandidateView
from it_matcher.utils.profile_text import build_profile_caption

logger = logging.getLogger(__name__)


def build_card_caption(
    candidate: CandidateView,
    translator: Translator,
    *,
    header: str | None = None,
    show_username: bool = False,
) -> str:
    return build_profile_caption(
        candidate.user,
        candidate.project,
        translator,
        header=header,
        show_username=show_username,
    )


async def send_card(
    message: Message,
    candidate: CandidateView,
    translator: Translator,
    reply_markup: InlineKeyboardMarkup,
    *,
    header: str | None = None,
    show_username: bool = False,
) -> None:
    caption = build_card_caption(
        candidate,
        translator,
        header=header,
        show_username=show_username,
    )
    if candidate.user.photo_file_id:
        try:
            await message.answer_photo(
                candidate.user.photo_file_id,
                caption=caption,
                reply_markup=reply_markup,
            )
            return
        except TelegramBadRequest:
            logger.warning(
                "Could not send photo for user %s",
                candidate.user.tg_id,
                exc_info=True,
            )
    await message.answer(caption, reply_markup=reply_markup)


async def send_card_to_chat(
    bot: Bot,
    chat_id: int,
    candidate: CandidateView,
    translator: Translator,
    reply_markup: InlineKeyboardMarkup,
    *,
    header: str | None = None,
    show_username: bool = False,
) -> None:
    caption = build_card_caption(
        candidate,
        translator,
        header=header,
        show_username=show_username,
    )
    if candidate.user.photo_file_id:
        try:
            await bot.send_photo(
                chat_id,
                candidate.user.photo_file_id,
                caption=caption,
                reply_markup=reply_markup,
            )
            return
        except TelegramBadRequest:
            logger.warning(
                "Could not send photo for user %s",
                candidate.user.tg_id,
                exc_info=True,
            )
    await bot.send_message(chat_id, caption, reply_markup=reply_markup)
