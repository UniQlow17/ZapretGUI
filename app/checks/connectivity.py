import urllib.error
import urllib.request

from app.constants import DISCORD_URL, HTTP_TIMEOUT, YOUTUBE_URL


def check_url(url: str) -> bool:
    """Проверка доступности URL (GET с редиректом)."""
    req = urllib.request.Request(url, method="GET")
    req.add_header(
        "User-Agent",
        "Mozilla/5.0 (Windows NT 10.0; rv:109.0) Gecko/20100101 Firefox/115.0",
    )
    try:
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as r:
            return 200 <= r.status < 400
    except (urllib.error.URLError, OSError):
        return False


def check_discord() -> bool:
    return check_url(DISCORD_URL)


def check_youtube() -> bool:
    return check_url(YOUTUBE_URL)
