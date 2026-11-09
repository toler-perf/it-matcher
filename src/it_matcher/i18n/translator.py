import json
from functools import lru_cache
from importlib.resources import files

from it_matcher.db.enums import Language


class Translator:
    def __init__(self, language: Language, messages: dict[str, str]) -> None:
        self.language = language
        self._messages = messages

    def __call__(self, key: str, **kwargs: object) -> str:
        template = self._messages.get(key, key)
        if kwargs:
            return template.format(**kwargs)
        return template


def _read_messages(language: Language) -> dict[str, str]:
    path = files("it_matcher.i18n").joinpath("locales", f"{language.value}.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    return {str(key): str(value) for key, value in data.items()}


@lru_cache
def _messages(language: Language) -> dict[str, str]:
    messages = _read_messages(Language.RU)
    if language is not Language.RU:
        messages.update(_read_messages(language))
    return messages


@lru_cache
def get_translator(language: Language) -> Translator:
    return Translator(language, _messages(language))
