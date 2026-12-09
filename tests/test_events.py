from types import SimpleNamespace

import config
from cogs.events import EventsCog


def test_admin_mention_help_lists_current_vbot_commands(monkeypatch):
    monkeypatch.setattr(config, "PREFIXES", ["?"])
    cog = EventsCog.__new__(EventsCog)
    cog.bot = SimpleNamespace(user=SimpleNamespace(name="v-bot"))
    message = SimpleNamespace(
        author=SimpleNamespace(
            display_avatar=SimpleNamespace(url="https://example.invalid/avatar"),
        )
    )

    embed = cog._build_admin_embed(message)
    rendered = "\n".join(
        [embed.title or "", embed.description or ""]
        + [f"{field.name}\n{field.value}" for field in embed.fields]
    ).lower()

    assert "?mute" in rendered
    assert "?clear" in rendered
    assert "?warm" in rendered
    assert "?help mod" in rendered
    assert "announcement" not in rendered
    assert "twitch" not in rendered
    assert "youtube" not in rendered
    assert "set_api" not in rendered
    assert "api_status" not in rendered


def test_owner_mention_help_lists_existing_owner_commands(monkeypatch):
    monkeypatch.setattr(config, "PREFIXES", ["?"])
    cog = EventsCog.__new__(EventsCog)
    cog.bot = SimpleNamespace(user=SimpleNamespace(name="v-bot"), guilds=[])
    author = SimpleNamespace(
        display_avatar=SimpleNamespace(url="https://example.invalid/avatar"),
    )
    message = SimpleNamespace(
        author=author,
        guild=SimpleNamespace(
            me=SimpleNamespace(
                guild_permissions=SimpleNamespace(administrator=True),
            )
        ),
    )

    embed = cog._build_owner_embed(message)
    rendered = "\\n".join(
        [embed.title or "", embed.description or ""]
        + [f"{field.name}\\n{field.value}" for field in embed.fields]
    ).lower()

    assert "?servers" in rendered
    assert "?killswitch" in rendered
    assert "?owner_list" in rendered
    assert "?status" not in rendered

def test_servers_file_uses_configured_data_directory():
    from pathlib import Path

    import cogs.events as events
    from storage_paths import data_path

    import panel

    assert Path(events.SERVERS_FILE) == data_path("servers.txt")
    assert Path(panel.SERVERS_FILE) == Path(events.SERVERS_FILE)


def test_servers_file_writer_creates_runtime_snapshot(monkeypatch, tmp_path):
    import asyncio

    import cogs.events as events

    target = tmp_path / "runtime" / "servers.txt"
    target.parent.mkdir(parents=True)
    monkeypatch.setattr(events, "SERVERS_FILE", target)

    cog = events.EventsCog.__new__(events.EventsCog)
    cog.bot = SimpleNamespace(
        guilds=[
            SimpleNamespace(name="Example", id=123),
            SimpleNamespace(name="Second", id=456),
        ]
    )
    cog._servers_snapshot = None

    asyncio.run(cog._write_servers_file())

    assert target.read_text(encoding="utf-8").splitlines() == [
        "2 connected server(s):",
        "",
        "Example (id: 123)",
        "Second (id: 456)",
    ]
    assert cog._servers_snapshot is not None
