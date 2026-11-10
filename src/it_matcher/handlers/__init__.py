from aiogram import Router

from it_matcher.handlers import (
    common,
    likes,
    matching,
    onboarding,
    placeholders,
    profile,
    start,
)

routers: list[Router] = [
    common.router,
    start.router,
    onboarding.router,
    profile.router,
    matching.router,
    likes.router,
    placeholders.router,
]

__all__ = ["routers"]
