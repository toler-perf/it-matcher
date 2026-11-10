from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InaccessibleMessage,
    InlineKeyboardMarkup,
    Message,
)
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.models import User
from it_matcher.i18n import Translator
from it_matcher.keyboards import (
    MatchReactionCallback,
    MenuActionFilter,
    reaction_keyboard,
)
from it_matcher.repositories.matching import CandidateView
from it_matcher.services import MatchingService, is_onboarded
from it_matcher.utils.card import send_card, send_card_to_chat
from it_matcher.utils.notifications import notify_partner
from it_matcher.utils.telegram import safe_delete

router = Router(name="matching")


async def _send_card_from_callback(
    callback: CallbackQuery,
    candidate: CandidateView,
    translator: Translator,
) -> None:
    markup = reaction_keyboard(translator, candidate.user.tg_id)
    if isinstance(callback.message, Message):
        await send_card(callback.message, candidate, translator, markup)
    elif callback.bot is not None:
        await send_card_to_chat(
            callback.bot,
            callback.from_user.id,
            candidate,
            translator,
            markup,
        )


async def _reply(
    callback: CallbackQuery,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    if isinstance(callback.message, InaccessibleMessage | Message):
        await callback.message.answer(text, reply_markup=reply_markup)
    elif callback.bot is not None:
        await callback.bot.send_message(
            callback.from_user.id,
            text,
            reply_markup=reply_markup,
        )


@router.message(MenuActionFilter("search"))
async def start_search(
    message: Message,
    state: FSMContext,
    translator: Translator,
    db_user: User,
    session: AsyncSession,
) -> None:
    await state.clear()

    if not is_onboarded(db_user):
        await message.answer(translator("profile.not_ready"))
        return

    service = MatchingService(session)
    candidate = await service.next_profile(db_user)
    if candidate is None:
        await message.answer(translator("matching.empty"))
        return

    markup = reaction_keyboard(translator, candidate.user.tg_id)
    await send_card(message, candidate, translator, markup)


@router.callback_query(MatchReactionCallback.filter())
async def react_to_candidate(
    callback: CallbackQuery,
    callback_data: MatchReactionCallback,
    state: FSMContext,
    translator: Translator,
    db_user: User,
    session: AsyncSession,
) -> None:
    if not is_onboarded(db_user):
        await callback.answer(translator("profile.not_ready"), show_alert=True)
        return

    if callback_data.action not in {"like", "dislike"}:
        await callback.answer()
        return

    await state.clear()
    service = MatchingService(session)
    outcome = await service.react(
        db_user,
        callback_data.target_id,
        liked=callback_data.action == "like",
    )
    if outcome is None:
        await callback.answer(translator("matching.unavailable"), show_alert=True)
        return

    await notify_partner(callback.bot, outcome)
    await safe_delete(callback.message)

    candidate = await service.next_profile(db_user)
    if candidate is None:
        await _reply(callback, translator("matching.empty"))
    else:
        await _send_card_from_callback(callback, candidate, translator)

    if outcome.matched:
        await callback.answer(translator("matching.matched"))
    else:
        await callback.answer()
