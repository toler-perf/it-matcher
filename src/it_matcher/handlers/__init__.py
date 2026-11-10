from aiogram import Router

from it_matcher.handlers import (
    common,
    likes,
    matches,
    matching,
    onboarding,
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
    matches.router,
]

__all__ = ["routers"]
