from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from it_matcher.db.enums import Language
from it_matcher.db.models import User
from it_matcher.i18n.translator import get_translator


class I18nMiddleware(BaseMiddleware):
    def __init__(self, default_language: Language = Language.RU) -> None:
        self._default_language = default_language

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        db_user = data.get("db_user")
        language = db_user.language_code if isinstance(db_user, User) else self._default_language
        data["translator"] = get_translator(language)
        return await handler(event, data)
