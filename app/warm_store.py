"""Persistent, guild-scoped storage for moderation reports (warm)."""

import logging
import threading
from datetime import datetime, timezone
from storage_paths import data_path

from safe_json import JsonStoreError, atomic_write, cache_put, load_cached

logger = logging.getLogger("v-bot")
STORE_FILE = data_path("warm_reports.json")
_LOCK = threading.RLock()
MAX_REPORTS_PER_GUILD = 2000


def _normalize(data: object) -> dict:
    if not isinstance(data, dict):
        raise JsonStoreError(f"Invalid warm report store structure in {STORE_FILE}")
    reports = data.get("reports")
    if not isinstance(reports, list):
        raise JsonStoreError(f"Invalid warm reports list in {STORE_FILE}")
    clean = []
    for index, item in enumerate(reports):
        if not isinstance(item, dict):
            raise JsonStoreError(f"Invalid warm report record at index {index} in {STORE_FILE}")
        if any(
            not isinstance(item.get(key), int)
            or isinstance(item.get(key), bool)
            or item[key] <= 0
            for key in ("guild_id", "target_id", "reporter_id")
        ):
            raise JsonStoreError(f"Invalid warm report identifiers at index {index} in {STORE_FILE}")
        created_at = item.get("created_at")
        if not isinstance(created_at, str):
            raise JsonStoreError(f"Invalid warm report timestamp at index {index} in {STORE_FILE}")
        try:
            parsed_timestamp = datetime.fromisoformat(created_at)
            if parsed_timestamp.tzinfo is None or parsed_timestamp.utcoffset() is None:
                raise ValueError("timestamp must include a timezone")
            normalized_timestamp = parsed_timestamp.astimezone(timezone.utc).isoformat(timespec="seconds")
        except (OverflowError, ValueError):
            raise JsonStoreError(
                f"Invalid warm report timestamp at index {index} in {STORE_FILE}"
            ) from None
        reason = item.get("reason", "")
        if not isinstance(reason, str):
            raise JsonStoreError(f"Invalid warm report reason at index {index} in {STORE_FILE}")
        clean.append({
            "guild_id": item["guild_id"],
            "target_id": item["target_id"],
            "reporter_id": item["reporter_id"],
            "created_at": normalized_timestamp,
            "reason": reason[:1000],
        })
    return {"reports": clean}


def _snapshot() -> dict:
    """Shared, read-only view of the store: never mutate it, build new lists instead."""
    return load_cached(STORE_FILE, {"reports": []}, _normalize)


def _save_unlocked(reports: list[dict]) -> bool:
    """Persist already-normalized reports and refresh the cache on success."""
    data = {"reports": reports}
    try:
        atomic_write(STORE_FILE, data, mode=0o600)
    except JsonStoreError:
        logger.exception("Unable to persist warm reports.")
        return False
    cache_put(STORE_FILE, data)
    return True


def _target_indices(reports: list[dict], guild_id: int, target_id: int) -> list[int]:
    return [
        index for index, report in enumerate(reports)
        if report["guild_id"] == guild_id and report["target_id"] == target_id
    ]


def add(guild_id: int, target_id: int, reporter_id: int, reason: str = "") -> tuple[bool, dict | None]:
    with _LOCK:
        reports = _snapshot()["reports"]
        if sum(1 for r in reports if r["guild_id"] == guild_id) >= MAX_REPORTS_PER_GUILD:
            return False, None
        report = {
            "guild_id": guild_id,
            "target_id": target_id,
            "reporter_id": reporter_id,
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "reason": reason.strip()[:1000],
        }
        if not _save_unlocked([*reports, report]):
            return False, None
        return True, dict(report)


def delete_for_target(guild_id: int, target_id: int, report_number: int) -> tuple[bool, dict | None]:
    """Delete a 1-based report number from one target's guild-scoped report list."""
    if report_number < 1:
        return False, None
    with _LOCK:
        reports = _snapshot()["reports"]
        matching_indices = _target_indices(reports, guild_id, target_id)
        if report_number > len(matching_indices):
            return False, None
        store_index = matching_indices[report_number - 1]
        removed = dict(reports[store_index])
        remaining = reports[:store_index] + reports[store_index + 1:]
        if not _save_unlocked(remaining):
            return False, None
        return True, removed


def for_target(guild_id: int, target_id: int) -> list[dict]:
    with _LOCK:
        reports = _snapshot()["reports"]
        return [dict(reports[i]) for i in _target_indices(reports, guild_id, target_id)]


def delete_reports_for_target(
    guild_id: int,
    target_id: int,
    report_numbers: list[int] | None,
) -> tuple[bool, list[dict]]:
    """Delete selected 1-based report numbers, or all reports when numbers is None."""
    if report_numbers is not None and (
        not report_numbers or any(number < 1 for number in report_numbers)
    ):
        return False, []

    with _LOCK:
        reports = _snapshot()["reports"]
        matching_indices = _target_indices(reports, guild_id, target_id)
        if report_numbers is None:
            selected_numbers = list(range(1, len(matching_indices) + 1))
        else:
            selected_numbers = sorted(set(report_numbers))
            if any(number > len(matching_indices) for number in selected_numbers):
                return False, []

        if not selected_numbers:
            return False, []

        selected_store_indices = {matching_indices[number - 1] for number in selected_numbers}
        removed = [dict(reports[index]) for index in sorted(selected_store_indices)]
        remaining = [r for index, r in enumerate(reports) if index not in selected_store_indices]
        if not _save_unlocked(remaining):
            return False, []
        return True, removed
