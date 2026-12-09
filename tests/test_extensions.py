from extensions import BASE_EXTENSIONS, get_extensions


def test_v_bot_does_not_load_content_integrations():
    extensions = get_extensions(dangerous_enabled=False)

    assert "cogs.twitch" not in extensions
    assert "cogs.youtube" not in extensions
    assert "cogs.annonce" not in extensions
    assert "cogs.api_config" not in extensions


def test_v_bot_keeps_moderation_and_security_extensions():
    extensions = get_extensions(dangerous_enabled=False)

    assert "cogs.events" in extensions
    assert "cogs.security" in extensions
    assert "cogs.moderation" in extensions
    assert "cogs.warm" in extensions
    assert "cogs.owner" in extensions
    assert "cogs.help_cog" in extensions
    assert set(extensions) == set(BASE_EXTENSIONS)
