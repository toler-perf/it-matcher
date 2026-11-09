from urllib.parse import urlparse


def normalize_url(raw: str) -> str | None:
    candidate = raw.strip()
    if not candidate or any(char.isspace() for char in candidate):
        return None
    if "://" not in candidate:
        candidate = f"https://{candidate}"
    parsed = urlparse(candidate)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    host = parsed.hostname
    if not host or ("." not in host and host != "localhost"):
        return None
    return candidate
