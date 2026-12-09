import subprocess

from app import updater


def test_current_commit_is_a_sha_or_empty(monkeypatch):
    monkeypatch.setattr(
        updater, "_run_git",
        lambda *args, **kwargs: subprocess.CompletedProcess(args=["git", *args], returncode=0, stdout="a" * 40, stderr=""),
    )
    commit = updater.current_commit()
    assert len(commit) == 40
    assert all(char in "0123456789abcdef" for char in commit)


def test_requirements_changed_returns_false_for_same_commit():
    assert updater.requirements_changed("abc", "abc") is False
    assert updater.requirements_changed("", "def") is False
    assert updater.requirements_changed("abc", "") is False


def test_rollback_code_uses_verified_commit_and_hard_reset(monkeypatch):
    calls = []

    def fake_run_git(*args, **kwargs):
        calls.append(args)
        if args == ("rev-parse", "--verify", "--quiet", f'{"a" * 40}^{{commit}}'):
            return subprocess.CompletedProcess(args=["git", *args], returncode=0, stdout="b" * 40, stderr="")
        return subprocess.CompletedProcess(args=["git", *args], returncode=0, stdout="", stderr="")

    monkeypatch.setattr(updater, "_run_git", fake_run_git)
    ok, message = updater.rollback_code("a" * 40)
    assert ok is True
    assert "bbbbbbb" in message
    assert calls == [
        ("status", "--porcelain"),
        ("rev-parse", "--verify", "--quiet", f'{"a" * 40}^{{commit}}'),
        ("reset", "--hard", "b" * 40),
    ]



def test_update_code_refuses_tracked_local_changes(monkeypatch):
    calls = []

    def fake_run_git(*args, **kwargs):
        calls.append(args)
        if args == ("symbolic-ref", "--quiet", "--short", "HEAD"):
            return subprocess.CompletedProcess(args=["git", *args], returncode=0, stdout="main\n", stderr="")
        return subprocess.CompletedProcess(
            args=["git", *args], returncode=0, stdout=" M app/security.py\n", stderr=""
        )

    monkeypatch.setattr(updater, "_run_git", fake_run_git)
    ok, changed, message = updater.update_code()

    assert not ok
    assert not changed
    assert "tracked local modifications" in message.lower()
    assert calls == [("symbolic-ref", "--quiet", "--short", "HEAD"), ("status", "--porcelain")]


def test_rollback_code_refuses_tracked_local_changes(monkeypatch):
    calls = []

    def fake_run_git(*args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(
            args=["git", *args], returncode=0, stdout=" M app/security.py\n", stderr=""
        )

    monkeypatch.setattr(updater, "_run_git", fake_run_git)
    ok, message = updater.rollback_code("a" * 40)

    assert not ok
    assert "tracked local modifications" in message.lower()
    assert calls == [("status", "--porcelain")]



def test_git_runner_handles_missing_executable(monkeypatch):
    def missing_git(*args, **kwargs):
        raise FileNotFoundError("git executable not found")

    monkeypatch.setattr(updater.subprocess, "run", missing_git)
    result = updater._run_git("status", "--porcelain")

    assert result.returncode == 127
    assert "git executable not found" in result.stderr


def test_update_code_refuses_non_main_branch_before_fetching(monkeypatch):
    calls = []

    def fake_run_git(*args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(
            args=["git", *args], returncode=0, stdout="feature/test\n", stderr=""
        )

    monkeypatch.setattr(updater, "_run_git", fake_run_git)
    ok, changed, message = updater.update_code()

    assert not ok
    assert not changed
    assert "only allowed from the main branch" in message.lower()
    assert calls == [("symbolic-ref", "--quiet", "--short", "HEAD")]
