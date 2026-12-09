import asyncio
from collections import defaultdict, deque
from types import SimpleNamespace

import config
import security_log
from cogs.security import SecurityCog


def test_anti_raid_alert_is_throttled_once_per_guild(monkeypatch):
    cog = SecurityCog.__new__(SecurityCog)
    cog._joins = defaultdict(deque)
    cog._alerts = {}
    events = []
    monkeypatch.setattr(config, "ANTI_RAID_THRESHOLD", 2)
    monkeypatch.setattr(config, "SUSPICIOUS_ACTION_WINDOW", 30.0)
    monkeypatch.setattr("cogs.security.time.monotonic", lambda: 100.0)
    monkeypatch.setattr(security_log, "log_security_event", lambda message, actor=None: events.append((message, actor)))

    async def scenario():
        for user_id in (101, 102, 103, 104):
            member = SimpleNamespace(guild=SimpleNamespace(id=55), id=user_id)
            await cog.on_member_join(member)

    asyncio.run(scenario())

    assert len(events) == 1
    assert "guild=55" in events[0][0]
    assert events[0][1] is None
