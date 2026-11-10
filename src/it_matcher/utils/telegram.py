import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import (
    CallbackQuery,
    InaccessibleMessage,
    InlineKeyboardMarkup,
    Message,
    ReplyKeyboardMarkup,
)

logger = logging.getLogger(__name__)

ReplyMarkup = InlineKeyboardMarkup | ReplyKeyboardMarkup


async def safe_delete(message: Message | InaccessibleMessage | None) -> None:
    if not isinstance(message, Message):
        return
    try:
        await message.delete()
    except TelegramAPIError as exc:
        logger.debug("Could not delete message %s: %s", message.message_id, exc)


async def safe_send_message(
    bot: Bot,
    chat_id: int,
    text: str,
    reply_markup: ReplyMarkup | None = None,
) -> bool:
    try:
        await bot.send_message(chat_id, text, reply_markup=reply_markup)
    except TelegramAPIError as exc:
        logger.warning("Could not send message to %s: %s", chat_id, exc)
        return False
    return True


async def safe_edit_text(
    message: Message,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> bool:
    try:
        await message.edit_text(text, reply_markup=reply_markup)
    except TelegramBadRequest as exc:
        if "message is not modified" in str(exc).lower():
            return True
        logger.debug("Could not edit message %s: %s", message.message_id, exc)
        return False
    except TelegramAPIError as exc:
        logger.warning("Could not edit message %s: %s", message.message_id, exc)
        return False
    return True


async def safe_edit_caption(
    message: Message,
    caption: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> bool:
    try:
        await message.edit_caption(caption=caption, reply_markup=reply_markup)
    except TelegramBadRequest as exc:
        if "message is not modified" in str(exc).lower():
            return True
        logger.debug("Could not edit caption %s: %s", message.message_id, exc)
        return False
    except TelegramAPIError as exc:
        logger.warning("Could not edit caption %s: %s", message.message_id, exc)
        return False
    return True


async def edit_or_send(
    callback: CallbackQuery,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    if isinstance(callback.message, Message) and await safe_edit_text(
        callback.message,
        text,
        reply_markup,
    ):
        return
    if callback.bot is not None:
        await safe_send_message(
            callback.bot,
            callback.from_user.id,
            text,
            reply_markup,
        )
