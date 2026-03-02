import ctypes
import sys


def is_admin() -> bool:
    """Проверка, запущено ли приложение от имени администратора (Windows)."""
    if sys.platform != "win32":
        return True
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False
