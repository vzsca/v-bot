import json

import pytest

from safe_json import JsonStoreError, atomic_write, load_object


def test_load_missing_file_returns_default(tmp_path):
    path = tmp_path / "store.json"
    assert load_object(path, {"ok": True}) == {"ok": True}


def test_load_corrupt_file_raises(tmp_path):
    path = tmp_path / "store.json"
    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(JsonStoreError):
        load_object(path, {})


def test_atomic_write_round_trip(tmp_path):
    path = tmp_path / "store.json"
    atomic_write(path, {"value": 42})
    assert json.loads(path.read_text(encoding="utf-8")) == {"value": 42}
    assert not path.with_name(".store.json.tmp").exists()


def test_load_cached_rereads_only_when_the_file_changes(tmp_path, monkeypatch):
    import safe_json

    path = tmp_path / "store.json"
    path.write_text('{"value": 1}', encoding="utf-8")
    reads = []
    original = safe_json.load_object
    monkeypatch.setattr(safe_json, "load_object", lambda p, d: reads.append(p) or original(p, d))

    first = safe_json.load_cached(path, {}, lambda data: data)
    second = safe_json.load_cached(path, {}, lambda data: data)
    assert first is second and len(reads) == 1

    # An edit from another process (different size) is picked up on the next read.
    path.write_text('{"value": 22}', encoding="utf-8")
    assert safe_json.load_cached(path, {}, lambda data: data) == {"value": 22}
    assert len(reads) == 2


def test_load_cached_does_not_cache_failures(tmp_path):
    import pytest

    import safe_json

    path = tmp_path / "broken.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(safe_json.JsonStoreError):
        safe_json.load_cached(path, {}, lambda data: data)

    path.write_text('{"ok": true}', encoding="utf-8")
    assert safe_json.load_cached(path, {}, lambda data: data) == {"ok": True}


def test_cache_put_serves_the_value_just_written(tmp_path, monkeypatch):
    import safe_json

    path = tmp_path / "written.json"
    safe_json.atomic_write(path, {"a": 1})
    safe_json.cache_put(path, {"a": 1})
    monkeypatch.setattr(safe_json, "load_object", lambda *a: (_ for _ in ()).throw(AssertionError("re-read")))

    assert safe_json.load_cached(path, {}, lambda data: data) == {"a": 1}
