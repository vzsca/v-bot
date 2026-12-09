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
