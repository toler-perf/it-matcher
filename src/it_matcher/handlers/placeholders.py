from aiogram import Router
from aiogram.types import Message

from it_matcher.i18n import Translator
from it_matcher.keyboards import MenuActionFilter

router = Router(name="placeholders")


@router.message(MenuActionFilter("profile"))
async def profile_placeholder(message: Message, translator: Translator) -> None:
    await message.answer(translator("placeholder.coming_soon"))


@router.message(MenuActionFilter("likes"))
async def likes_placeholder(message: Message, translator: Translator) -> None:
    await message.answer(translator("placeholder.coming_soon"))


@router.message(MenuActionFilter("matches"))
async def matches_placeholder(message: Message, translator: Translator) -> None:
    await message.answer(translator("placeholder.coming_soon"))


@router.message(MenuActionFilter("search"))
async def search_placeholder(message: Message, translator: Translator) -> None:
    await message.answer(translator("placeholder.coming_soon"))
