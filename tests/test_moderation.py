import asyncio
from unittest.mock import Mock

import discord
import pytest

from cogs.moderation import ModerationCog


@pytest.mark.parametrize(
    ("invocation_message", "expected_limit"),
    [
        (object(), 4),
        (None, 3),
    ],
    ids=("prefix-command", "slash-command"),
)
def test_clear_purges_requested_count_plus_only_prefix_invocation(
    invocation_message, expected_limit
):
    captured = {}
    sent = []

    class FakeChannel:
        async def purge(self, *, limit):
            captured["limit"] = limit

    class FakeContext:
        message = invocation_message
        channel = FakeChannel()

        async def send(self, content, **kwargs):
            sent.append((content, kwargs))

    asyncio.run(ModerationCog.clear.callback(ModerationCog.__new__(ModerationCog), FakeContext(), 3))

    assert captured["limit"] == expected_limit
    assert sent
    assert "3 messages deleted" in sent[0][0]


def test_mute_success_is_not_reported_as_failure_when_dm_http_request_fails(monkeypatch):
    timeout_calls = []
    sent = []

    class FakeMember:
        mention = "<@42>"

        async def timeout(self, duration, *, reason):
            timeout_calls.append((duration, reason))

        async def send(self, content):
            raise discord.HTTPException(Mock(), "DM delivery failed")

    class FakeGuild:
        name = "Test guild"

    class FakeContext:
        guild = FakeGuild()

        async def send(self, content, **kwargs):
            sent.append(content)

    monkeypatch.setattr("cogs.moderation.checks.can_manage_member", lambda ctx, member: True)
    monkeypatch.setattr("cogs.moderation.checks.can_bot_manage_member", lambda ctx, member: True)

    asyncio.run(
        ModerationCog.mute.callback(
            ModerationCog.__new__(ModerationCog),
            FakeContext(),
            FakeMember(),
            5,
            reason="Test reason",
        )
    )

    assert timeout_calls == [(pytest.approx(__import__("datetime").timedelta(minutes=5)), "Test reason")]
    assert len(sent) == 1
    assert "has been muted" in sent[0]
    assert "rejected the moderation request" not in sent[0]
