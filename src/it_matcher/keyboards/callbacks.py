from aiogram.filters.callback_data import CallbackData


class LanguageCallback(CallbackData, prefix="lang"):
    code: str


class RoleCallback(CallbackData, prefix="role"):
    value: str


class HasProjectCallback(CallbackData, prefix="has_project"):
    value: str


class ProfileCallback(CallbackData, prefix="profile"):
    action: str


class FlowCallback(CallbackData, prefix="flow"):
    action: str


class MatchReactionCallback(CallbackData, prefix="match"):
    action: str
    target_id: int


class LikeActionCallback(CallbackData, prefix="like"):
    action: str
    index: int
    target_id: int | None = None


class MatchesNavCallback(CallbackData, prefix="matches"):
    action: str
    index: int
