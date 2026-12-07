import logging

import security_log


def test_security_event_is_persisted_and_logged(tmp_path, monkeypatch, caplog):
    log_file = tmp_path / "security.log"
    monkeypatch.setattr(security_log, "LOG_FILE", log_file)

    with caplog.at_level(logging.INFO, logger="v-bot.security"):
        security_log.log_security_event("Sensitive action accepted", "owner-123")

    assert "Sensitive action accepted" in log_file.read_text(encoding="utf-8")
    assert "[owner-123]" in log_file.read_text(encoding="utf-8")
    assert "Sensitive action accepted" in caplog.text


def test_security_event_sanitizes_control_characters(tmp_path, monkeypatch):
    log_file = tmp_path / "security.log"
    monkeypatch.setattr(security_log, "LOG_FILE", log_file)

    security_log.log_security_event("first\nsecond\rthird", "actor\nforged")

    content = log_file.read_text(encoding="utf-8")
    assert "first second third" in content
    assert "[actor forged]" in content
    assert "\nsecond" not in content
