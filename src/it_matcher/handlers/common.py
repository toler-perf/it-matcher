from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from it_matcher.i18n import Translator
from it_matcher.keyboards import main_menu_keyboard

router = Router(name="common")


@router.message(Command("help"))
async def help_handler(message: Message, translator: Translator) -> None:
    await message.answer(translator("common.commands.help"))


@router.message(Command("cancel"))
async def cancel_handler(
    message: Message,
    state: FSMContext,
    translator: Translator,
) -> None:
    await state.clear()
    await message.answer(
        translator("common.commands.cancelled"),
        reply_markup=main_menu_keyboard(translator),
    )


@router.message(Command("menu"))
async def menu_handler(
    message: Message,
    state: FSMContext,
    translator: Translator,
) -> None:
    await state.clear()
    await message.answer(
        translator("menu.title"),
        reply_markup=main_menu_keyboard(translator),
    )
