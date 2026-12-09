from storage_paths import ROOT, data_path


def test_data_path_uses_configured_persistent_directory(tmp_path, monkeypatch):
    target = tmp_path / "persistent"
    monkeypatch.setenv("VBOT_DATA_DIR", str(target))

    result = data_path("state.json")

    assert result == target / "state.json"
    assert target.is_dir()


def test_data_path_defaults_to_repository_root(monkeypatch):
    monkeypatch.delenv("VBOT_DATA_DIR", raising=False)

    assert data_path("state.json") == ROOT / "state.json"


def test_data_path_rejects_path_traversal():
    import pytest

    with pytest.raises(ValueError):
        data_path("../outside.json")

    with pytest.raises(ValueError):
        data_path(r"..\\outside.json")
