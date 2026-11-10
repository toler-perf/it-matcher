from aiogram import Router

from it_matcher.handlers import common, onboarding, placeholders, profile, start

routers: list[Router] = [
    common.router,
    start.router,
    onboarding.router,
    profile.router,
    placeholders.router,
]

__all__ = ["routers"]
