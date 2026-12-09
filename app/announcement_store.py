"""Guild-isolated announcement storage with atomic, fail-safe transactions."""

import copy
import logging
import threading
from pathlib import Path

from safe_json import JsonStoreError, atomic_write, cache_put, load_cached

logger = logging.getLogger("v-bot")
CONFIG_FILE = Path(__file__).resolve().parent.parent / "annonce_config.json"
_LOCK = threading.RLock()


def _normalize(data: object) -> dict:
    if not isinstance(data, dict):
        raise JsonStoreError(f"Invalid announcement configuration structure in {CONFIG_FILE}")
    announcements = data.get("announcements")
    if not isinstance(announcements, list):
        raise JsonStoreError(f"Invalid announcements structure in {CONFIG_FILE}")
    clean = []
    for item in announcements:
        if not isinstance(item, dict):
            continue
        if not isinstance(item.get("guild_id"), int) or item["guild_id"] <= 0:
            continue
        if not isinstance(item.get("id"), int) or item["id"] < 1:
            continue
        clean.append(item)
    return {"announcements": clean}


def _load_unlocked() -> dict:
    """Return the cached, normalized store (shared: callers must copy before mutating)."""
    return load_cached(CONFIG_FILE, {"announcements": []}, _normalize)


def _save_unlocked(data: dict) -> bool:
    clean = _normalize(data)
    try:
        atomic_write(CONFIG_FILE, clean)
    except JsonStoreError:
        logger.exception("Unable to atomically save announcement configuration.")
        return False
    cache_put(CONFIG_FILE, clean)
    return True


def load() -> dict:
    """Return a private copy that the caller may modify."""
    with _LOCK:
        return copy.deepcopy(_load_unlocked())


def save(data: dict) -> bool:
    with _LOCK:
        return _save_unlocked(data)


def transaction(mutator) -> tuple[bool, object]:
    with _LOCK:
        working = copy.deepcopy(_load_unlocked())
        result = mutator(working)
        if not _save_unlocked(working):
            return False, None
        return True, result


def for_guild(data: dict, guild_id: int) -> list[dict]:
    return [
        a for a in data.get("announcements", [])
        if isinstance(a, dict) and a.get("guild_id") == guild_id and isinstance(a.get("id"), int)
    ]


def find(data: dict, guild_id: int, announcement_id: int) -> dict | None:
    return next((a for a in for_guild(data, guild_id) if a["id"] == announcement_id), None)


def next_id(data: dict, guild_id: int) -> int:
    return max((a["id"] for a in for_guild(data, guild_id)), default=0) + 1


def add(data: dict, announcement: dict) -> dict:
    guild_id = announcement["guild_id"]
    announcement = dict(announcement)
    announcement["id"] = next_id(data, guild_id)
    data.setdefault("announcements", []).append(announcement)
    return announcement


def remove(data: dict, guild_id: int, announcement_id: int) -> bool:
    announcement = find(data, guild_id, announcement_id)
    if not announcement:
        return False
    data["announcements"].remove(announcement)
    return True
