from aiogram import Router

from it_matcher.handlers import common, matching, onboarding, placeholders, profile, start

routers: list[Router] = [
    common.router,
    start.router,
    onboarding.router,
    profile.router,
    matching.router,
    placeholders.router,
]

__all__ = ["routers"]
