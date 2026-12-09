import os

import pytest

os.environ.setdefault("DISCORD_TOKEN", "ci-dummy-token")
os.environ.setdefault("OWNER_PRINCIPAL_ID", "1")
os.environ.setdefault("OWNERS_SECONDARY_IDS", "")
os.environ.setdefault("DANGEROUS_COMMANDS_ENABLED", "false")


def _security_module():
    import security

    return security


def test_multiple_action_codes_can_be_active(tmp_path, monkeypatch):
    security = _security_module()
    monkeypatch.setattr(security, "_ACTION_CODE_FILE", tmp_path / "action_codes.json")
    first, _ = security.issue_action_code("raid")
    second, _ = security.issue_action_code("dmall")

    assert first != second
    assert security._consume_action_code(first, "raid")
    assert security._consume_action_code(second, "dmall")
    assert not security._consume_action_code(first, "raid")
    assert not security._consume_action_code(second, "dmall")


def test_action_code_cannot_be_used_for_another_action(tmp_path, monkeypatch):
    security = _security_module()
    monkeypatch.setattr(security, "_ACTION_CODE_FILE", tmp_path / "action_codes.json")
    code, _ = security.issue_action_code("raid")

    assert not security._consume_action_code(code, "dmall")
    assert security._consume_action_code(code, "raid")
    assert not security._consume_action_code(code, "raid")


def test_action_code_rejects_empty_action(tmp_path, monkeypatch):
    security = _security_module()
    monkeypatch.setattr(security, "_ACTION_CODE_FILE", tmp_path / "action_codes.json")
    code, _ = security.issue_action_code("raid")

    assert not security._consume_action_code(code, "")
    assert security._consume_action_code(code, "raid")


def test_expired_codes_are_removed(tmp_path, monkeypatch):
    security = _security_module()
    monkeypatch.setattr(security, "_ACTION_CODE_FILE", tmp_path / "action_codes.json")
    monkeypatch.setattr(security.config, "ACTION_CODE_TTL", -1)

    code, _ = security.issue_action_code("raid")

    assert not security._consume_action_code(code, "raid")
    assert security._load_codes() == []


def test_corrupt_action_code_store_is_not_overwritten(tmp_path, monkeypatch):
    import pytest

    from safe_json import JsonStoreError

    security = _security_module()
    store = tmp_path / "action_codes.json"
    original = "{corrupt security data"
    store.write_text(original, encoding="utf-8")
    monkeypatch.setattr(security, "_ACTION_CODE_FILE", store)

    with pytest.raises(JsonStoreError):
        security.issue_action_code("raid")

    assert store.read_text(encoding="utf-8") == original


def test_corrupt_action_code_store_rejects_code_consumption(tmp_path, monkeypatch):
    import pytest

    from safe_json import JsonStoreError

    security = _security_module()
    store = tmp_path / "action_codes.json"
    store.write_text("{corrupt security data", encoding="utf-8")
    monkeypatch.setattr(security, "_ACTION_CODE_FILE", store)

    with pytest.raises(JsonStoreError):
        security._consume_action_code("123456", "raid")


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {"codes": "not-a-list"},
        {"codes": [None]},
        {"codes": [{"code_hash": "bad", "action": "raid", "expires_at": 123}]},
        {"codes": [{"code_hash": "a" * 64, "action": "", "expires_at": 123}]},
        {"codes": [{"code_hash": "a" * 64, "action": "raid", "expires_at": True}]},
    ],
)
def test_invalid_action_code_schema_is_rejected_without_overwrite(tmp_path, monkeypatch, payload):
    import json
    import pytest

    from safe_json import JsonStoreError

    security = _security_module()
    store = tmp_path / "action_codes.json"
    original = json.dumps(payload)
    store.write_text(original, encoding="utf-8")
    monkeypatch.setattr(security, "_ACTION_CODE_FILE", store)

    with pytest.raises(JsonStoreError):
        security.issue_action_code("raid")

    assert store.read_text(encoding="utf-8") == original


def test_action_code_rejects_whitespace_only_action(tmp_path, monkeypatch):
    security = _security_module()
    monkeypatch.setattr(security, "_ACTION_CODE_FILE", tmp_path / "action_codes.json")

    with pytest.raises(ValueError, match="non-empty string"):
        security.issue_action_code("   ")

    assert not (tmp_path / "action_codes.json").exists()


def test_action_code_normalizes_action_whitespace(tmp_path, monkeypatch):
    security = _security_module()
    monkeypatch.setattr(security, "_ACTION_CODE_FILE", tmp_path / "action_codes.json")
    code, _ = security.issue_action_code("  sensitive_action  ")

    assert security._consume_action_code(code, "sensitive_action")
