from aiogram import Dispatcher

from it_matcher.config import get_settings
from it_matcher.db.enums import Language
from it_matcher.db.session import get_session_factory
from it_matcher.handlers import routers
from it_matcher.i18n import I18nMiddleware
from it_matcher.middlewares import DbSessionMiddleware, UserMiddleware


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
    dispatcher.include_routers(*routers)
    return dispatcher
