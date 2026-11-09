import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from it_matcher.config import get_settings
from it_matcher.db.enums import Language
from it_matcher.db.session import dispose_engine, get_session_factory
from it_matcher.logging import setup_logging
from it_matcher.middlewares.db import DbSessionMiddleware
from it_matcher.middlewares.user import UserMiddleware

logger = logging.getLogger(__name__)


async def run() -> None:
    settings = get_settings()
    setup_logging(settings.log_level)

    bot = Bot(
        token=settings.bot_token.get_secret_value(),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dispatcher = Dispatcher()
    dispatcher.update.outer_middleware(
        DbSessionMiddleware(get_session_factory()),
    )
    dispatcher.update.outer_middleware(
        UserMiddleware(Language(settings.default_language)),
    )

    try:
        logger.info("Starting bot in long polling mode")
        await dispatcher.start_polling(bot)
    finally:
        await bot.session.close()
        await dispose_engine()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
