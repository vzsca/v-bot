import asyncio
from types import SimpleNamespace

import pytest

from cogs.dangerous_safe import DangerousSafeCog
from exceptions import CommandAlreadyRunning
from state import state


def test_rejected_concurrent_invocation_does_not_release_active_lock():
    cog = DangerousSafeCog.__new__(DangerousSafeCog)
    cog._context_keys = {}

    def make_context():
        return SimpleNamespace(
            command=SimpleNamespace(qualified_name="sensitive-test"),
            guild=SimpleNamespace(id=123),
            author=SimpleNamespace(id=456),
        )

    active_context = make_context()
    rejected_context = make_context()
    key = ("sensitive-test", 123)
    state.running_commands.discard(key)

    async def scenario():
        await cog.cog_before_invoke(active_context)
        with pytest.raises(CommandAlreadyRunning):
            await cog.cog_before_invoke(rejected_context)

        await cog.cog_command_error(rejected_context, RuntimeError("rejected invocation"))
        assert key in state.running_commands

        await cog.cog_command_error(active_context, RuntimeError("active invocation failed"))
        assert key not in state.running_commands

    try:
        asyncio.run(scenario())
    finally:
        state.running_commands.discard(key)
