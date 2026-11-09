from aiogram import Router

from it_matcher.handlers import common, onboarding, placeholders, start

routers: list[Router] = [
    common.router,
    start.router,
    onboarding.router,
    placeholders.router,
]

__all__ = ["routers"]
