from cogs.info import _format_attachment_list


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

    assert _format_attachment_list(attachments) == "\n".join(attachments)


def test_snipe_attachment_field_only_includes_first_ten_attachments():
    attachments = [f"https://cdn.example.invalid/{index}.png" for index in range(12)]

    value = _format_attachment_list(attachments)

    assert "9.png" in value
    assert "10.png" not in value
    assert "11.png" not in value
