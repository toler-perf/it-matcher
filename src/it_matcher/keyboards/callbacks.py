from aiogram.filters.callback_data import CallbackData


class LanguageCallback(CallbackData, prefix="lang"):
    code: str


class RoleCallback(CallbackData, prefix="role"):
    value: str


class HasProjectCallback(CallbackData, prefix="has_project"):
    value: str


class ProfileCallback(CallbackData, prefix="profile"):
    action: str


class MatchReactionCallback(CallbackData, prefix="match"):
    action: str
    target_id: int
