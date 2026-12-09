# Migrating content announcements to Noscape Bot 3

V-Bot no longer runs Twitch or YouTube polling. Use [Noscape Bot 3](https://github.com/vzsca/noscape-bot-3) for those integrations.

## Before changing anything

1. Stop V-Bot and Noscape Bot 3.
2. Back up the V-Bot data directory.
3. Do not mount the same writable data directory into both bots while both are running.

## Persistent data

The announcement and per-server credential stores intentionally keep the same filenames and compatible record shapes:

- `annonce_config.json` — existing announcement definitions and IDs.
- `api_credentials.json` — credentials configured separately for each Discord server.

Copy only these files from V-Bot's data directory to Noscape Bot 3's data directory. Do not copy the whole V-Bot directory: owner state, action codes and security logs belong to V-Bot.

For local installations, the source is the V-Bot repository directory unless `VBOT_DATA_DIR` is set. The destination is Noscape Bot 3's configured `NOSCAPE_DATA_DIR` (or its repository directory by default).

For Docker/Launcher installations, copy the two files between the old V-Bot persistent volume and the Noscape Bot 3 persistent volume using a temporary utility container. Mount the source volume read-only and keep both bot containers stopped during the copy. Use the actual volume names configured by your deployment; do not assume the names.

## API credentials

Per-server credentials in `api_credentials.json` are compatible with Noscape Bot 3. After starting Bot 3, verify each server with `n!api_status`.

V-Bot also supported a shared API configured through its `.env` file and an allow-list in `api_config_access.json`. Noscape Bot 3 deliberately uses per-server credentials only. For each server that relied on the old shared API, configure its credentials again with `n!set_api twitch` and/or `n!set_api yt`. Do not copy `api_config_access.json` or the old global API values into the new bot.

## Validation

1. Start Noscape Bot 3 with its own token and persistent data directory.
2. Run `n!annonces` in each migrated server and confirm the existing entries are present.
3. Run `n!api_status` and reconfigure any missing per-server credentials.
4. Test one Twitch and one YouTube announcement in a dedicated test server before relying on the migrated setup.
5. Keep the backup until both integrations and persistence have been checked after a restart.

The migration copies existing configuration; it does not guarantee delivery continuity during the cutover. Stop V-Bot before enabling the equivalent polling in Noscape Bot 3 to avoid duplicate announcements.
