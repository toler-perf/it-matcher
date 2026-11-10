from aiogram import Bot

from it_matcher.i18n import get_translator
from it_matcher.services.matching import ReactionOutcome
from it_matcher.utils.telegram import safe_send_message


async def notify_partner(bot: Bot | None, outcome: ReactionOutcome) -> None:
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
