import json
import os

from app.constants import get_app_dir

# Файл конфигурации в папке с exe/скриптом (доступен для записи)
CONFIG_FILE = os.path.join(get_app_dir(), "config.json")


def get_config_path() -> str:
    """Путь к файлу конфигурации."""
    return CONFIG_FILE


def load_full_config() -> dict:
    """Загрузить config.json.
    Формат: {"zapret_path": str, "work_conf": [bat_name, ...]}.
    Поддержка старого формата: если файл — массив строк, считается work_conf.
    """
    default = {"zapret_path": "", "work_conf": []}
    if not os.path.isfile(CONFIG_FILE):
        return default.copy()
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return {"zapret_path": "", "work_conf": [x for x in data if isinstance(x, str)]}
        if not isinstance(data, dict):
            return default.copy()
        return {
            "zapret_path": (data.get("zapret_path") or "").strip(),
            "work_conf": data.get("work_conf", []) if isinstance(data.get("work_conf"), list) else [],
        }
    except (json.JSONDecodeError, OSError):
        return default.copy()


def save_full_config(data: dict) -> None:
    """Сохранить config.json."""
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


def get_zapret_path_from_config() -> str:
    """Путь к zapret из config (для отображения в UI)."""
    return load_full_config().get("zapret_path", "") or ""


def set_zapret_path(path: str) -> None:
    """Сохранить путь к zapret в config."""
    data = load_full_config()
    data["zapret_path"] = path.strip() if path else ""
    save_full_config(data)


def load_working_strategies() -> list[tuple[str, str]]:
    """Загрузить список работающих стратегий (work_conf).
    Возвращает [(display_name, bat_name), ...].
    """
    data = load_full_config()
    work_conf = data.get("work_conf") or []
    return [
        (name.rsplit(".", 1)[0], name)
        for name in work_conf
        if isinstance(name, str) and name.strip()
    ]


def save_working_strategies(working_list: list[tuple[str, str]]) -> None:
    """Сохранить список работающих стратегий в config."""
    data = load_full_config()
    data["work_conf"] = [bat_name for _display, bat_name in working_list]
    save_full_config(data)
