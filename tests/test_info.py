import asyncio
from datetime import UTC, datetime, timedelta

from cogs.info import InfoCog, _format_attachment_list
from state import state


def test_snipe_attachment_field_stays_within_discord_embed_limit():
    attachments = [f"https://cdn.example.invalid/attachment/{index}/" + ("x" * 180) for index in range(10)]

    value = _format_attachment_list(attachments)

    assert len(value) <= 1024
    assert value.endswith("...")


def test_snipe_attachment_field_preserves_short_attachment_list():
    attachments = [
        "https://cdn.example.invalid/one.png",
        "https://cdn.example.invalid/two.png",
    ]

    assert _format_attachment_list(attachments) == "\\n".join(attachments)


def test_snipe_attachment_field_only_includes_first_ten_attachments():
    attachments = [f"https://cdn.example.invalid/{index}.png" for index in range(12)]

    value = _format_attachment_list(attachments)

    assert "9.png" in value
    assert "10.png" not in value
    assert "11.png" not in value


def test_snipe_skips_invalid_and_future_timestamps(monkeypatch):
    now = datetime.now(UTC)
    channel_id = 987654
    monkeypatch.setitem(
        state.sniped_messages,
        channel_id,
        [
            {"content": "invalid", "time": None},
            {"content": "malformed", "time": "not-a-timestamp"},
            {"content": "future", "time": now + timedelta(minutes=1)},
            {"content": "valid", "time": (now - timedelta(minutes=1)).isoformat()},
        ],
    )
    sent = []

    class FakeContext:
        channel = type("FakeChannel", (), {"id": channel_id})()

        async def send(self, content=None, **kwargs):
            sent.append((content, kwargs))

    asyncio.run(InfoCog.snipe.callback(InfoCog.__new__(InfoCog), FakeContext(), 1))

    assert len(sent) == 1
    assert sent[0][0] is None
    assert sent[0][1]["embed"].description == "valid"
    assert sent[0][1]["embed"].timestamp is not None


def test_snipe_reports_no_message_when_all_timestamps_are_invalid(monkeypatch):
    channel_id = 987655
    monkeypatch.setitem(
        state.sniped_messages,
        channel_id,
        [{"content": "invalid", "time": None}],
    )
    sent = []

    class FakeContext:
        channel = type("FakeChannel", (), {"id": channel_id})()

        async def send(self, content=None, **kwargs):
            sent.append(content)

    asyncio.run(InfoCog.snipe.callback(InfoCog.__new__(InfoCog), FakeContext(), 1))

    assert sent == ["❌ No deleted message found."]
