# Security notes

## Permissions

Moderation commands use centralized checks plus Discord member/role hierarchy validation. The bot never exposes raw exception text to Discord users.

## Owner UI

Interactive owner panels verify both permanent-owner status and the owner ID that created the session on every interaction.

## Snipe

Deleted-message snapshots are only available to users with `Manage Messages` (or owner authorization) and are retained in memory for a limited period.

## Warm reports

The `warm` and `lst warm` commands require `Moderate Members` (or owner authorization), respect the global kill switch, and store reports scoped to the current guild. Reports contain the target ID, reporter ID, UTC timestamp, and optional reason. The JSON store is written atomically with owner-only file permissions where supported. Keep the bot host and backups access-controlled; reports are moderation records, not proof of wrongdoing.

## Sensitive commands

`raid`, `remove_raid`, `dmall`, and `spam` are in a separate Cog and are disabled by default. Invalid amounts are rejected rather than silently clamped.

## Local panel

The local panel can modify the bot's `.env` and therefore must be treated as a full administrative surface. Do not expose it through an unauthenticated network service.
