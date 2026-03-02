import os
import subprocess

from app.constants import get_embedded_zapret_dir
from app.services.config import get_zapret_path_from_config, load_full_config


def get_zapret_dir() -> str | None:
    """Актуальный каталог zapret: из config или папка по умолчанию, если существует."""
    data = load_full_config()
    path = (data.get("zapret_path") or "").strip()
    if path and os.path.isdir(path):
        return path
    default = get_embedded_zapret_dir()
    if os.path.isdir(default):
        return default
    return None


def get_bat_files() -> list[tuple[str, str]]:
    """Список пар (отображаемое имя, имя .bat файла) для general*.bat в каталоге zapret."""
    zapret_dir = get_zapret_dir()
    if not zapret_dir or not os.path.isdir(zapret_dir):
        return []
    result = []
    for name in sorted(os.listdir(zapret_dir)):
        if not name.lower().endswith(".bat") or not name.startswith("general"):
            continue
        path = os.path.join(zapret_dir, name)
        if not os.path.isfile(path):
            continue
        display = name.rsplit(".", 1)[0]
        result.append((display, name))
    return result


_current_bat_process = None


def run_bat(bat_name: str) -> None:
    """Запуск .bat в фоне (через cmd). Скрипт сам стартует winws и завершается."""
    global _current_bat_process
    zapret_dir = get_zapret_dir()
    if not zapret_dir:
        return
    path = os.path.join(zapret_dir, bat_name)
    if not os.path.isfile(path):
        return
    if _current_bat_process is not None:
        try:
            _current_bat_process.kill()
            _current_bat_process.wait(timeout=5)
        except Exception:
            pass
        _current_bat_process = None
    _current_bat_process = subprocess.Popen(
        ["cmd", "/c", path],
        cwd=zapret_dir,
        creationflags=subprocess.CREATE_NO_WINDOW,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def stop_zapret() -> None:
    """Остановка winws.exe. Завершаем cmd и делаем taskkill по winws.exe."""
    global _current_bat_process
    if _current_bat_process is not None:
        try:
            _current_bat_process.kill()
            _current_bat_process.wait(timeout=5)
        except Exception:
            pass
        _current_bat_process = None
    try:
        taskkill = os.path.join(
            os.environ.get("SystemRoot", "C:\\Windows"), "System32", "taskkill.exe"
        )
        subprocess.run(
            [taskkill, "/F", "/IM", "winws.exe", "/T"],
            capture_output=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=10,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
