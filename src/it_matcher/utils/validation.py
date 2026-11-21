from urllib.parse import urlparse

from it_matcher.i18n import Translator

MAX_LINK_LENGTH = 512
MAX_HOST_LABEL_LENGTH = 63
ALLOWED_SCHEMES = frozenset({"http", "https"})

_FIELD_MESSAGE_KEYS = {
    "name": "onboarding.name.invalid",
    "bio": "onboarding.bio.invalid",
    "project_name": "onboarding.project.name.invalid",
    "project_description": "onboarding.project.description.invalid",
    "project_link": "onboarding.project.link.invalid",
}


class InputValidationError(ValueError):
    """Ошибка пользовательского ввода с полем и причиной для локализации."""

    def __init__(self, field: str, reason: str, *, limit: int | None = None) -> None:
        super().__init__(f"{field}: {reason}")
        self.field = field
        self.reason = reason
        self.limit = limit


def validation_error_text(translator: Translator, error: InputValidationError) -> str:
    base = translator(_FIELD_MESSAGE_KEYS.get(error.field, "common.validation.invalid"))
    hint = translator(
        f"common.validation.{error.reason}",
        limit=error.limit or 0,
    )
    return f"{base} {hint}"


def require_text(raw: str, field: str, *, min_len: int, max_len: int) -> str:
    value = raw.strip()
    if not value:
        raise InputValidationError(field, "empty")
    if len(value) < min_len:
        raise InputValidationError(field, "too_short", limit=min_len)
    if len(value) > max_len:
        raise InputValidationError(field, "too_long", limit=max_len)
    return value


def _is_valid_host(host: str) -> bool:
    if host == "localhost":
        return True

    labels = host.split(".")
    if len(labels) < 2:
        return False

    for label in labels:
        if not label or len(label) > MAX_HOST_LABEL_LENGTH:
            return False
        if label.startswith("-") or label.endswith("-"):
            return False
        if not all(char.isalnum() or char == "-" for char in label):
            return False
    return True


def parse_project_link(raw: str) -> str:
    candidate = raw.strip()
    if not candidate:
        raise InputValidationError("project_link", "empty")
    if any(char.isspace() for char in candidate):
        raise InputValidationError("project_link", "whitespace")

    if "://" not in candidate:
        candidate = f"https://{candidate}"

    try:
        parsed = urlparse(candidate)
    except ValueError as exc:
        raise InputValidationError("project_link", "bad_host") from exc

    if parsed.scheme not in ALLOWED_SCHEMES:
        raise InputValidationError("project_link", "bad_scheme")

    if len(candidate) > MAX_LINK_LENGTH:
        raise InputValidationError("project_link", "too_long", limit=MAX_LINK_LENGTH)

    host = parsed.hostname
    if not host:
        raise InputValidationError("project_link", "missing_host")

    try:
        _ = parsed.port
    except ValueError as exc:
        raise InputValidationError("project_link", "bad_host") from exc

    if not _is_valid_host(host.lower()):
        raise InputValidationError("project_link", "bad_host")

    return candidate


def normalize_url(raw: str) -> str | None:
    """Обратно совместимая обёртка: возвращает None вместо исключения."""
    try:
        return parse_project_link(raw)
    except InputValidationError:
        return None
