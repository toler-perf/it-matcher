from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from it_matcher.db.models import User
from it_matcher.i18n import Translator
from it_matcher.keyboards import language_keyboard, main_menu_keyboard
from it_matcher.services import is_onboarded
from it_matcher.states import OnboardingStates

router = Router(name="start")


@router.message(CommandStart())
async def start_handler(
    message: Message,
    state: FSMContext,
    translator: Translator,
    db_user: User,
) -> None:
    await state.clear()

    if is_onboarded(db_user):
        await message.answer(
            translator("menu.title"),
            reply_markup=main_menu_keyboard(translator),
        )
        return

    await state.set_state(OnboardingStates.language)
    await message.answer(
        translator("onboarding.language.prompt"),
        reply_markup=language_keyboard(),
    )
