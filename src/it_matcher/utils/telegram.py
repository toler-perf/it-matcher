import logging

from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.types import InaccessibleMessage, InlineKeyboardMarkup, Message

logger = logging.getLogger(__name__)


async def safe_delete(message: Message | InaccessibleMessage | None) -> None:
    if not isinstance(message, Message):
        return
    try:
        await message.delete()
    except TelegramBadRequest as exc:
        logger.debug("Could not delete message %s: %s", message.message_id, exc)


async def safe_send_message(
    bot: Bot,
    chat_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> bool:
    try:
        await bot.send_message(chat_id, text, reply_markup=reply_markup)
    except (TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter) as exc:
        logger.warning("Could not send message to %s: %s", chat_id, exc)
        return False
    return True
