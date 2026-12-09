from datetime import UTC, datetime
import json
import time

import pytest

import state as state_module
from state import BotState


def test_temp_owner_rejects_invalid_duration():
    state = BotState()
    with pytest.raises(ValueError):
        state.add_temp_owner(123, 456, 0)


def test_temp_owner_is_valid_until_expiry():
    state = BotState()
    state.add_temp_owner(123, 456, 60)
    assert state.is_temp_authorized(123, 456)
    assert not state.is_temp_authorized(124, 456)


def test_temp_owner_expires():
    state = BotState()
    state.add_temp_owner(123, 456, 1)
    state.temp_authorized_users[(123, 456)] = time.time() - 1
    assert not state.is_temp_authorized(123, 456)
    assert (123, 456) not in state.temp_authorized_users


def test_kill_switch_enable_fails_closed_when_persistence_fails(monkeypatch):
    state = BotState()
    monkeypatch.setattr(BotState, "_save_persistent_state", lambda self: False)

    assert not state.set_kill_switch(True)
    assert state.kill_switch is True


def test_kill_switch_disable_failure_preserves_enabled_state(monkeypatch):
    state = BotState()
    state.kill_switch = True
    monkeypatch.setattr(BotState, "_save_persistent_state", lambda self: False)

    assert not state.set_kill_switch(False)
    assert state.kill_switch is True


def test_kill_switch_disable_failure_does_not_enable_an_inactive_switch(monkeypatch):
    state = BotState()
    monkeypatch.setattr(BotState, "_save_persistent_state", lambda self: False)

    assert not state.set_kill_switch(False)
    assert state.kill_switch is False


def test_snipe_bucket_respects_limit():
    state = BotState()
    for i in range(4):
        state.add_sniped(1, {"id": i}, 2)
    assert [x["id"] for x in state.sniped_messages[1]] == [3, 2]


def test_clean_snipes_discards_malformed_entries():
    state = BotState()
    state.sniped_messages[1] = [{"id": 1, "time": "not-a-date"}]
    assert state.clean_snipes(900) == 1
    assert 1 not in state.sniped_messages


def test_snipe_timestamp_accepts_utc_z_suffix():
    state = BotState()
    timestamp = state._snipe_timestamp({"time": "2026-10-22T10:00:00Z"})

    assert timestamp == datetime(2026, 10, 22, 10, tzinfo=UTC).timestamp()


def test_persistent_state_rejects_boolean_values_as_ids(tmp_path, monkeypatch):
    state_file = tmp_path / "bot_state.json"
    state_file.write_text(
        json.dumps(
            {
                "kill_switch": False,
                "disabled_guilds": [True, 123],
                "created_raid_channels": {"456": [True, 789]},
                "created_raid_roles": {"456": [False, 987]},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(state_module, "STATE_FILE", state_file)

    loaded = BotState()

    assert loaded.disabled_guilds == {123}
    assert loaded.created_raid_channels == {456: {789}}
    assert loaded.created_raid_roles == {456: {987}}


@pytest.mark.parametrize("invalid_value", ["false", "true", 0, 1, None, [], {}])
def test_persistent_state_fails_closed_for_non_boolean_kill_switch(
    tmp_path, monkeypatch, invalid_value
):
    state_file = tmp_path / "bot_state.json"
    state_file.write_text(
        json.dumps({"kill_switch": invalid_value, "disabled_guilds": [123]}),
        encoding="utf-8",
    )
    monkeypatch.setattr(state_module, "STATE_FILE", state_file)

    loaded = BotState()

    assert loaded.kill_switch is True
    # Other valid state is still loaded despite the malformed switch field.
    assert loaded.disabled_guilds == {123}


def test_persistent_state_keeps_valid_false_kill_switch_disabled(tmp_path, monkeypatch):
    state_file = tmp_path / "bot_state.json"
    state_file.write_text(json.dumps({"kill_switch": False}), encoding="utf-8")
    monkeypatch.setattr(state_module, "STATE_FILE", state_file)

    assert BotState().kill_switch is False
