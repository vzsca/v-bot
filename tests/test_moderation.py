import asyncio
from types import SimpleNamespace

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
