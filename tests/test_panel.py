import panel


def test_cmd_start_keeps_bot_output_out_of_panel_terminal(monkeypatch, tmp_path):
    import subprocess

    main_file = tmp_path / "main.py"
    main_file.write_text("# test bot entry point", encoding="utf-8")
    python_exe = tmp_path / ("python.exe" if panel.IS_WINDOWS else "python")
    python_exe.write_text("", encoding="utf-8")
    pid_file = tmp_path / "bot.pid"
    captured = {}

    class FakeProcess:
        pid = 12345

    def fake_popen(command, **kwargs):
        captured.update(kwargs)
        return FakeProcess()

    monkeypatch.setattr(panel, "ROOT", tmp_path)
    monkeypatch.setattr(panel, "PYTHON_EXE", python_exe)
    monkeypatch.setattr(panel, "BOT_PID_FILE", pid_file)
    monkeypatch.setattr(panel, "is_running", iter([False, True]).__next__)
    monkeypatch.setattr(panel, "_write_process_metadata", lambda pid: None)
    monkeypatch.setattr(panel.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(panel.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(panel.subprocess, "CREATE_NO_WINDOW", 0x08000000, raising=False)

    assert panel.cmd_start() is True
    assert captured["stdin"] == subprocess.DEVNULL
    assert captured["stdout"] == subprocess.DEVNULL
    assert captured["stderr"] == subprocess.DEVNULL
    assert pid_file.read_text(encoding="utf-8") == "12345"
    if panel.IS_WINDOWS:
        assert captured["creationflags"] == subprocess.CREATE_NO_WINDOW
    else:
        assert captured["start_new_session"] is True



def test_cmd_check_updates_reports_available_commits(monkeypatch, capsys):
    monkeypatch.setattr(
        panel.updater,
        "repository_status",
        lambda: (True, 2, 0, "2 update(s) available from origin/main."),
    )

    panel.cmd_check_updates()

    output = capsys.readouterr().out
    assert "2 update(s) available" in output
    assert "Run 'update'" in output


def test_cmd_update_refuses_to_run_while_bot_is_active(monkeypatch, capsys):
    monkeypatch.setattr(panel, "is_running", lambda: True)
    monkeypatch.setattr(
        panel.updater,
        "repository_status",
        lambda: (_ for _ in ()).throw(AssertionError("must not check or update")),
    )

    panel.cmd_update()

    assert "Stop v-bot before updating" in capsys.readouterr().out


def test_cmd_update_applies_fast_forward_and_logs(monkeypatch, capsys):
    commits = iter(["a" * 40, "b" * 40])
    monkeypatch.setattr(panel, "is_running", lambda: False)
    monkeypatch.setattr(panel, "input", lambda prompt: "y", raising=False)
    monkeypatch.setattr(
        panel.updater,
        "repository_status",
        lambda: (True, 1, 0, "1 update(s) available from origin/main."),
    )
    monkeypatch.setattr(panel.updater, "current_commit", lambda: next(commits))
    monkeypatch.setattr(panel.updater, "update_code", lambda: (True, True, "Source updated."))
    monkeypatch.setattr(panel.updater, "requirements_changed", lambda old, new: False)
    logged = []
    monkeypatch.setattr(
        panel.security_log,
        "log_security_event",
        lambda message, actor=None: logged.append((message, actor)),
    )

    panel.cmd_update()

    output = capsys.readouterr().out
    assert "Update completed" in output
    assert logged == [(f"Source updated from {'a' * 12} to {'b' * 12}", "panel")]


def test_cmd_update_rolls_back_when_dependency_install_fails(monkeypatch, capsys):
    commits = iter(["a" * 40, "b" * 40])
    installs = iter([False, True])
    monkeypatch.setattr(panel, "is_running", lambda: False)
    monkeypatch.setattr(panel, "input", lambda prompt: "yes", raising=False)
    monkeypatch.setattr(
        panel.updater,
        "repository_status",
        lambda: (True, 1, 0, "1 update(s) available from origin/main."),
    )
    monkeypatch.setattr(panel.updater, "current_commit", lambda: next(commits))
    monkeypatch.setattr(panel.updater, "update_code", lambda: (True, True, "Source updated."))
    monkeypatch.setattr(panel.updater, "requirements_changed", lambda old, new: True)
    monkeypatch.setattr(panel, "install_requirements", lambda upgrade=False: next(installs))
    rolled_back = []
    monkeypatch.setattr(
        panel.updater,
        "rollback_code",
        lambda commit: (rolled_back.append(commit) or True, "Source restored."),
    )

    panel.cmd_update()

    output = capsys.readouterr().out
    assert "Dependency installation failed" in output
    assert "Previous source and dependency versions restored" in output
    assert rolled_back == ["a" * 40]

def test_panel_uses_configured_runtime_paths():
    from pathlib import Path

    from storage_paths import data_path

    assert panel.SERVERS_FILE == data_path("servers.txt")
    assert panel.SECURITY_LOG_FILE == data_path("security.log")
    assert panel.LOG_FILE.name == "bot.log"
    assert isinstance(panel.LOG_FILE, Path)



def test_cmd_start_kills_child_if_process_metadata_cannot_be_written(monkeypatch, tmp_path, capsys):
    main_file = tmp_path / "main.py"
    main_file.write_text("# test bot entry point", encoding="utf-8")
    python_exe = tmp_path / ("python.exe" if panel.IS_WINDOWS else "python")
    python_exe.write_text("", encoding="utf-8")
    pid_file = tmp_path / "bot.pid"
    start_file = tmp_path / "bot.start"

    class FakeProcess:
        pid = 12345
        killed = False
        waited = False

        def kill(self):
            self.killed = True

        def wait(self, timeout=None):
            self.waited = True
            return 0

    process = FakeProcess()
    monkeypatch.setattr(panel, "ROOT", tmp_path)
    monkeypatch.setattr(panel, "PYTHON_EXE", python_exe)
    monkeypatch.setattr(panel, "BOT_PID_FILE", pid_file)
    monkeypatch.setattr(panel, "BOT_START_FILE", start_file)
    monkeypatch.setattr(panel, "is_running", lambda: False)
    monkeypatch.setattr(panel, "_write_process_metadata", lambda pid: (_ for _ in ()).throw(OSError("disk full")))
    monkeypatch.setattr(panel.subprocess, "Popen", lambda *args, **kwargs: process)

    assert panel.cmd_start() is False
    assert process.killed is True
    assert process.waited is True
    assert not pid_file.exists()
    assert not start_file.exists()
    assert "Failed to start the bot" in capsys.readouterr().out


def test_get_bot_pid_preserves_tracking_when_process_access_is_denied(monkeypatch, tmp_path):
    pid_file = tmp_path / "bot.pid"
    start_file = tmp_path / "bot.start"
    pid_file.write_text("12345", encoding="utf-8")
    start_file.write_text('{"pid":12345,"create_time":1.0,"started_at":1}', encoding="utf-8")

    def denied(pid):
        raise panel.psutil.AccessDenied(pid=pid)

    monkeypatch.setattr(panel, "BOT_PID_FILE", pid_file)
    monkeypatch.setattr(panel, "BOT_START_FILE", start_file)
    monkeypatch.setattr(panel.psutil, "Process", denied)

    assert panel._get_bot_pid() is None
    assert pid_file.read_text(encoding="utf-8") == "12345"
    assert start_file.exists()


def test_cmd_start_refuses_duplicate_when_tracked_process_is_unverifiable(
    monkeypatch, tmp_path, capsys
):
    main_file = tmp_path / "main.py"
    main_file.write_text("# test bot entry point", encoding="utf-8")
    python_exe = tmp_path / ("python.exe" if panel.IS_WINDOWS else "python")
    python_exe.write_text("", encoding="utf-8")
    pid_file = tmp_path / "bot.pid"
    start_file = tmp_path / "bot.start"
    pid_file.write_text("12345", encoding="utf-8")
    start_file.write_text(
        '{"pid":12345,"create_time":1.0,"started_at":1}', encoding="utf-8"
    )
    popen_calls = []

    monkeypatch.setattr(panel, "ROOT", tmp_path)
    monkeypatch.setattr(panel, "PYTHON_EXE", python_exe)
    monkeypatch.setattr(panel, "BOT_PID_FILE", pid_file)
    monkeypatch.setattr(panel, "BOT_START_FILE", start_file)
    monkeypatch.setattr(panel, "is_running", lambda: False)
    monkeypatch.setattr(
        panel.subprocess, "Popen", lambda *args, **kwargs: popen_calls.append(args)
    )

    assert panel.cmd_start() is False
    assert popen_calls == []
    assert "Cannot verify the tracked bot process" in capsys.readouterr().out
    assert pid_file.read_text(encoding="utf-8") == "12345"
    assert start_file.exists()



def test_has_unverifiable_process_tracking_requires_both_files(monkeypatch, tmp_path):
    pid_file = tmp_path / "bot.pid"
    start_file = tmp_path / "bot.start"
    monkeypatch.setattr(panel, "BOT_PID_FILE", pid_file)
    monkeypatch.setattr(panel, "BOT_START_FILE", start_file)

    assert panel.has_unverifiable_process_tracking() is False
    pid_file.write_text("12345", encoding="utf-8")
    assert panel.has_unverifiable_process_tracking() is False
    start_file.write_text('{"pid":12345,"create_time":1.0}', encoding="utf-8")
    assert panel.has_unverifiable_process_tracking() is True


def test_cmd_stop_refuses_when_tracked_process_is_unverifiable(monkeypatch, tmp_path, capsys):
    pid_file = tmp_path / "bot.pid"
    start_file = tmp_path / "bot.start"
    pid_file.write_text("12345", encoding="utf-8")
    start_file.write_text('{"pid":12345,"create_time":1.0}', encoding="utf-8")
    monkeypatch.setattr(panel, "BOT_PID_FILE", pid_file)
    monkeypatch.setattr(panel, "BOT_START_FILE", start_file)
    monkeypatch.setattr(panel, "_get_bot_pid", lambda: None)

    assert panel.cmd_stop() is False
    assert "Cannot verify the tracked bot process" in capsys.readouterr().out
    assert pid_file.exists() and start_file.exists()


def test_cmd_update_refuses_when_tracked_process_is_unverifiable(monkeypatch, tmp_path, capsys):
    pid_file = tmp_path / "bot.pid"
    start_file = tmp_path / "bot.start"
    pid_file.write_text("12345", encoding="utf-8")
    start_file.write_text('{"pid":12345,"create_time":1.0}', encoding="utf-8")
    monkeypatch.setattr(panel, "BOT_PID_FILE", pid_file)
    monkeypatch.setattr(panel, "BOT_START_FILE", start_file)
    monkeypatch.setattr(panel, "is_running", lambda: False)
    monkeypatch.setattr(
        panel.updater,
        "repository_status",
        lambda: (_ for _ in ()).throw(AssertionError("must not update while process state is unknown")),
    )

    panel.cmd_update()

    assert "refusing to update source files" in capsys.readouterr().out


def test_cmd_toggle_dangerous_refuses_when_tracked_process_is_unverifiable(
    monkeypatch, tmp_path, capsys
):
    pid_file = tmp_path / "bot.pid"
    start_file = tmp_path / "bot.start"
    pid_file.write_text("12345", encoding="utf-8")
    start_file.write_text('{"pid":12345,"create_time":1.0}', encoding="utf-8")
    monkeypatch.setattr(panel, "BOT_PID_FILE", pid_file)
    monkeypatch.setattr(panel, "BOT_START_FILE", start_file)
    monkeypatch.setattr(panel, "_dangerous_commands_enabled", lambda: False)
    monkeypatch.setattr(
        panel,
        "set_env_value",
        lambda *args: (_ for _ in ()).throw(AssertionError(".env must remain unchanged")),
    )

    panel.cmd_toggle_dangerous()

    assert "refusing to change runtime settings" in capsys.readouterr().out
    assert pid_file.exists() and start_file.exists()


def test_cmd_status_reports_unknown_for_unverifiable_tracked_process(
    monkeypatch, tmp_path, capsys
):
    pid_file = tmp_path / "bot.pid"
    start_file = tmp_path / "bot.start"
    pid_file.write_text("12345", encoding="utf-8")
    start_file.write_text('{"pid":12345,"create_time":1.0}', encoding="utf-8")
    monkeypatch.setattr(panel, "BOT_PID_FILE", pid_file)
    monkeypatch.setattr(panel, "BOT_START_FILE", start_file)
    monkeypatch.setattr(panel, "_owner_status", lambda: ("123", []))
    monkeypatch.setattr(panel, "_get_bot_pid", lambda: None)

    panel.cmd_status()

    output = capsys.readouterr().out
    assert "State: UNKNOWN (tracked process cannot be verified)" in output
    assert "State: INACTIVE" not in output

def test_read_process_metadata_accepts_valid_metadata(monkeypatch, tmp_path):
    start_file = tmp_path / "bot.start"
    start_file.write_text(
        '{"pid":12345,"create_time":1700000000.5,"started_at":1700000001}',
        encoding="utf-8",
    )
    monkeypatch.setattr(panel, "BOT_START_FILE", start_file)

    assert panel._read_process_metadata() == {
        "pid": 12345,
        "create_time": 1700000000.5,
        "started_at": 1700000001,
    }


def test_read_process_metadata_rejects_malformed_numeric_values(
    monkeypatch, tmp_path
):
    import json

    import pytest

    start_file = tmp_path / "bot.start"
    monkeypatch.setattr(panel, "BOT_START_FILE", start_file)
    invalid_records = [
        {"pid": True, "create_time": 1700000000.5, "started_at": 1700000001},
        {"pid": 12345, "create_time": True, "started_at": 1700000001},
        {"pid": 12345, "create_time": float("nan"), "started_at": 1700000001},
        {"pid": 12345, "create_time": float("inf"), "started_at": 1700000001},
        {"pid": 12345, "create_time": 1700000000.5, "started_at": True},
        {"pid": 12345, "create_time": 1700000000.5, "started_at": 1700000001.5},
        {"pid": 12345, "create_time": 1700000000.5, "started_at": "1700000001"},
    ]

    for record in invalid_records:
        start_file.write_text(json.dumps(record), encoding="utf-8")
        assert panel._read_process_metadata() is None

