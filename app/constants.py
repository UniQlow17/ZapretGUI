import os
import sys

# Таймауты
HTTP_TIMEOUT = 5
CHECK_AFTER_START_SEC = 7

# URL для проверки доступности
DISCORD_URL = "https://discord.com"
YOUTUBE_URL = "https://www.youtube.com"


def get_app_dir() -> str:
    """Каталог приложения: при сборке в exe — папка с .exe, иначе — корень проекта."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_embedded_zapret_dir() -> str:
    """Каталог zapret при сборке в exe (из sys._MEIPASS)."""
    if getattr(sys, "frozen", False):
        return os.path.join(sys._MEIPASS, "zapret")
    return os.path.join(get_app_dir(), "zapret")
