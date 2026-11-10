from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InaccessibleMessage, Message
from sqlalchemy.ext.asyncio import AsyncSession

from it_matcher.db.models import User
from it_matcher.i18n import Translator
from it_matcher.keyboards import (
    MatchesNavCallback,
    MenuActionFilter,
    matches_keyboard,
)
from it_matcher.repositories.matching import CandidateView
from it_matcher.services import MatchesService, is_onboarded
from it_matcher.utils import clamp_index
from it_matcher.utils.card import send_card, send_card_to_chat
from it_matcher.utils.telegram import safe_delete

router = Router(name="matches")


def _header(translator: Translator, *, index: int, total: int) -> str:
    return translator("matches.counter", current=index + 1, total=total)


async def _send_message_card(
    message: Message,
    candidate: CandidateView,
    translator: Translator,
    *,
    index: int,
    total: int,
) -> None:
    markup = matches_keyboard(
        translator,
        index=index,
        total=total,
        username=candidate.user.username,
    )
    await send_card(
        message,
        candidate,
        translator,
        markup,
        header=_header(translator, index=index, total=total),
        show_username=True,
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
    service: MatchesService,
) -> None:
    items = await service.list_matches(viewer_id)
    await safe_delete(callback.message)
    if not items:
        await _reply(callback, translator("matches.empty"))
        return

    index = clamp_index(index, len(items))
    candidate = items[index]
    markup = matches_keyboard(
        translator,
        index=index,
        total=len(items),
        username=candidate.user.username,
    )
    header = _header(translator, index=index, total=len(items))

    if isinstance(callback.message, Message):
        await send_card(
            callback.message,
            candidate,
            translator,
            markup,
            header=header,
            show_username=True,
        )
    elif callback.bot is not None:
        await send_card_to_chat(
            callback.bot,
            callback.from_user.id,
            candidate,
            translator,
            markup,
            header=header,
            show_username=True,
        )


@router.message(MenuActionFilter("matches"))
async def show_matches(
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

    service = MatchesService(session)
    items = await service.list_matches(db_user.tg_id)
    if not items:
        await message.answer(translator("matches.empty"))
        return

    await _send_message_card(
        message,
        items[0],
        translator,
        index=0,
        total=len(items),
    )


@router.callback_query(MatchesNavCallback.filter())
async def handle_matches_nav(
    callback: CallbackQuery,
    callback_data: MatchesNavCallback,
    state: FSMContext,
    translator: Translator,
    db_user: User,
    session: AsyncSession,
) -> None:
    if not is_onboarded(db_user):
        await callback.answer(translator("profile.not_ready"), show_alert=True)
        return

    await state.clear()
    if callback_data.action not in {"prev", "next"}:
        await callback.answer()
        return

    service = MatchesService(session)
    await _render_at(
        callback,
        db_user.tg_id,
        callback_data.index,
        translator,
        service,
    )
    await callback.answer()
