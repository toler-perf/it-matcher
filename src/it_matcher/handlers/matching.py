import logging

from aiogram import Bot, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InaccessibleMessage,
    InlineKeyboardMarkup,
    Message,
)
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.models import User
from it_matcher.i18n import Translator, get_translator
from it_matcher.keyboards import (
    MatchReactionCallback,
    MenuActionFilter,
    reaction_keyboard,
)
from it_matcher.repositories.matching import CandidateView
from it_matcher.services import MatchingService, ReactionOutcome, is_onboarded
from it_matcher.utils import build_profile_caption
from it_matcher.utils.telegram import safe_delete, safe_send_message

logger = logging.getLogger(__name__)

router = Router(name="matching")


def _card_payload(
    candidate: CandidateView,
    translator: Translator,
) -> tuple[str, InlineKeyboardMarkup]:
    caption = build_profile_caption(candidate.user, candidate.project, translator)
    markup = reaction_keyboard(translator, candidate.user.tg_id)
    return caption, markup


async def _send_card(
    message: Message,
    candidate: CandidateView,
    translator: Translator,
) -> None:
    caption, markup = _card_payload(candidate, translator)
    if candidate.user.photo_file_id:
        try:
            await message.answer_photo(
                candidate.user.photo_file_id,
                caption=caption,
                reply_markup=markup,
            )
            return
        except TelegramBadRequest:
            logger.warning(
                "Could not send photo for user %s",
                candidate.user.tg_id,
                exc_info=True,
            )
    await message.answer(caption, reply_markup=markup)


async def _send_card_from_callback(
    callback: CallbackQuery,
    candidate: CandidateView,
    translator: Translator,
) -> None:
    if isinstance(callback.message, Message):
        await _send_card(callback.message, candidate, translator)
        return

    bot = callback.bot
    if bot is None:
        return

    caption, markup = _card_payload(candidate, translator)
    if candidate.user.photo_file_id:
        try:
            await bot.send_photo(
                callback.from_user.id,
                candidate.user.photo_file_id,
                caption=caption,
                reply_markup=markup,
            )
            return
        except TelegramBadRequest:
            logger.warning(
                "Could not send photo for user %s",
                candidate.user.tg_id,
                exc_info=True,
            )
    await bot.send_message(callback.from_user.id, caption, reply_markup=markup)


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


async def _notify_partner(bot: Bot | None, outcome: ReactionOutcome) -> None:
    if bot is None:
        return

    partner = outcome.partner
    partner_translator = get_translator(partner.language_code)
    if outcome.matched and outcome.match_created:
        await safe_send_message(
            bot,
            partner.tg_id,
            partner_translator("notifications.matched"),
        )
    elif outcome.liked and (outcome.like_created or outcome.like_reactivated):
        await safe_send_message(
            bot,
            partner.tg_id,
            partner_translator("notifications.liked"),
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

    await _send_card(message, candidate, translator)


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

    await _notify_partner(callback.bot, outcome)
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
