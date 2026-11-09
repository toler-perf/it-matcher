from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from aiogram.types import User as TelegramUser
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.enums import Language
from it_matcher.repositories.users import UserRepository


def resolve_language(code: str | None, default: Language) -> Language:
    if code in (Language.RU, Language.EN):
        return Language(code)
    return default


class UserMiddleware(BaseMiddleware):
    def __init__(self, default_language: Language = Language.RU) -> None:
        self._default_language = default_language

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        session = data.get("session")
        telegram_user = data.get("event_from_user")

        if (
            isinstance(session, AsyncSession)
            and isinstance(telegram_user, TelegramUser)
            and not telegram_user.is_bot
        ):
            repository = UserRepository(session)
            db_user = await repository.upsert(
                tg_id=telegram_user.id,
                username=telegram_user.username,
                language_code=resolve_language(
                    telegram_user.language_code,
                    self._default_language,
                ),
            )
            data["db_user"] = db_user

        return await handler(event, data)
