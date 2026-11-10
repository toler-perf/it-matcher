from html import escape

from it_matcher.db.models import Project, User
from it_matcher.i18n import Translator

MAX_CAPTION_LENGTH = 1024


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def _escaped(text: str, limit: int) -> str:
    return escape(_truncate(text, limit))


def _truncate_html(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text

    cut = text[: limit - 5]
    last_lt = cut.rfind("<")
    if last_lt != -1 and ">" not in cut[last_lt:]:
        cut = cut[:last_lt]
    last_amp = cut.rfind("&")
    if last_amp != -1 and ";" not in cut[last_amp:]:
        cut = cut[:last_amp]
    if cut.count("<b>") > cut.count("</b>"):
        cut = f"{cut}</b>"
    return cut.rstrip() + "…"


def build_profile_caption(
    user: User,
    project: Project | None,
    translator: Translator,
    *,
    show_username: bool = False,
    header: str | None = None,
) -> str:
    role = (
        translator(f"onboarding.role.{user.role.value}")
        if user.role
        else translator("profile.empty")
    )
    looking_for = (
        translator(f"onboarding.role.{user.looking_for_role.value}")
        if user.looking_for_role
        else translator("profile.empty")
    )
    visibility = (
        translator("profile.visibility.active")
        if user.is_active
        else translator("profile.visibility.inactive")
    )

    lines: list[str] = []
    if header:
        lines.append(header)
    lines.append(f"<b>{_escaped(user.name or '', 100)}</b>")
    if show_username and user.username:
        lines.append(f"@{_escaped(user.username, 64)}")
    lines.extend(
        [
            f"{translator('profile.role')}: {role}",
            f"{translator('profile.looking_for')}: {looking_for}",
            f"{translator('profile.visibility')}: {visibility}",
            "",
            f"<b>{translator('profile.bio')}</b>",
            _escaped(user.bio or "", 250),
        ]
    )
    if project is not None:
        lines.extend(
            [
                "",
                f"<b>{translator('profile.project')}</b>",
                _escaped(project.name, 80),
                _escaped(project.description, 150),
                f"{translator('profile.project.link')}: {_escaped(project.link, 100)}",
            ]
        )
    return _truncate_html("\n".join(lines), MAX_CAPTION_LENGTH)
