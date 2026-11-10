from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InaccessibleMessage, Message
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.models import User
from it_matcher.i18n import Translator
from it_matcher.keyboards import (
    LikeActionCallback,
    MenuActionFilter,
    incoming_like_keyboard,
)
from it_matcher.repositories.matching import CandidateView
from it_matcher.services import LikesService, is_onboarded
from it_matcher.utils import clamp_index
from it_matcher.utils.card import send_card, send_card_to_chat
from it_matcher.utils.notifications import notify_partner
from it_matcher.utils.telegram import safe_delete

router = Router(name="likes")


def _header(translator: Translator, *, index: int, total: int) -> str:
    return translator("likes.counter", current=index + 1, total=total)


async def _send_message_card(
    message: Message,
    candidate: CandidateView,
    translator: Translator,
    *,
    index: int,
    total: int,
) -> None:
    markup = incoming_like_keyboard(
        translator,
        index=index,
        total=total,
        target_id=candidate.user.tg_id,
    )
    await send_card(
        message,
        candidate,
        translator,
        markup,
        header=_header(translator, index=index, total=total),
    )


async def _reply(callback: CallbackQuery, text: str) -> None:
    if isinstance(callback.message, InaccessibleMessage | Message):
        await callback.message.answer(text)
    elif callback.bot is not None:
        await callback.bot.send_message(callback.from_user.id, text)


async def _render_at(
    callback: CallbackQuery,
    viewer_id: int,
    index: int,
    translator: Translator,
    service: LikesService,
) -> None:
    items = await service.incoming(viewer_id)
    await safe_delete(callback.message)
    if not items:
        await _reply(callback, translator("likes.empty"))
        return

    index = clamp_index(index, len(items))
    candidate = items[index]
    markup = incoming_like_keyboard(
        translator,
        index=index,
        total=len(items),
        target_id=candidate.user.tg_id,
    )
    header = _header(translator, index=index, total=len(items))

    if isinstance(callback.message, Message):
        await send_card(callback.message, candidate, translator, markup, header=header)
    elif callback.bot is not None:
        await send_card_to_chat(
            callback.bot,
            callback.from_user.id,
            candidate,
            translator,
            markup,
            header=header,
        )


@router.message(MenuActionFilter("likes"))
async def show_likes(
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

    service = LikesService(session)
    items = await service.incoming(db_user.tg_id)
    if not items:
        await message.answer(translator("likes.empty"))
        return

    await _send_message_card(
        message,
        items[0],
        translator,
        index=0,
        total=len(items),
    )


@router.callback_query(LikeActionCallback.filter())
async def handle_like_action(
    callback: CallbackQuery,
    callback_data: LikeActionCallback,
    state: FSMContext,
    translator: Translator,
    db_user: User,
    session: AsyncSession,
) -> None:
    if not is_onboarded(db_user):
        await callback.answer(translator("profile.not_ready"), show_alert=True)
        return

    await state.clear()
    service = LikesService(session)
    action = callback_data.action

    if action in {"like", "dislike"}:
        if callback_data.target_id is None:
            await callback.answer(translator("matching.unavailable"), show_alert=True)
            return

        outcome = await service.respond(
            db_user,
            callback_data.target_id,
            liked=action == "like",
        )
        if outcome is None:
            await callback.answer(translator("matching.unavailable"), show_alert=True)
            await _render_at(
                callback,
                db_user.tg_id,
                callback_data.index,
                translator,
                service,
            )
            return

        await notify_partner(callback.bot, outcome)
        await _render_at(
            callback,
            db_user.tg_id,
            callback_data.index,
            translator,
            service,
        )
        if outcome.matched:
            await callback.answer(translator("matching.matched"))
        else:
            await callback.answer()
        return

    if action in {"prev", "next"}:
        await _render_at(
            callback,
            db_user.tg_id,
            callback_data.index,
            translator,
            service,
        )
        await callback.answer()
        return

    await callback.answer()
