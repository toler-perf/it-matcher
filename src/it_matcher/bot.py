import logging

from aiogram import Dispatcher
from aiogram.exceptions import TelegramAPIError
from aiogram.types import ErrorEvent

from it_matcher.config import get_settings
from it_matcher.db.enums import Language
from it_matcher.db.session import get_session_factory
from it_matcher.handlers import routers
from it_matcher.i18n import I18nMiddleware, get_translator
from it_matcher.middlewares import DbSessionMiddleware, UserMiddleware
from it_matcher.utils.telegram import safe_send_message

logger = logging.getLogger(__name__)


def create_dispatcher() -> Dispatcher:
    settings = get_settings()
    default_language = Language(settings.default_language)

    dispatcher = Dispatcher()
    dispatcher.update.outer_middleware(
        DbSessionMiddleware(get_session_factory()),
    )
    dispatcher.update.outer_middleware(
        UserMiddleware(default_language),
    )
    dispatcher.update.outer_middleware(
        I18nMiddleware(default_language),
    )

    translator = get_translator(default_language)

    @dispatcher.errors()
    async def handle_error(event: ErrorEvent) -> bool:
        logger.error(
            "Unhandled error while processing update",
            exc_info=event.exception,
        )
        text = translator("common.errors.unexpected")
        update = event.update

        callback = update.callback_query
        if callback is not None:
            try:
                await callback.answer(text, show_alert=True)
                return True
            except TelegramAPIError as exc:
                logger.warning("Could not answer callback in error handler: %s", exc)
            if callback.bot is not None:
                await safe_send_message(
                    callback.bot,
                    callback.from_user.id,
                    text,
                )
            return True

        message = update.message or update.edited_message
        if message is not None and message.bot is not None:
            await safe_send_message(message.bot, message.chat.id, text)
        return True

    dispatcher.include_routers(*routers)
    return dispatcher
