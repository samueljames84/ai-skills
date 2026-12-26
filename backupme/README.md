# backupme

An AI skill that creates **backup, restore and setup scripts** for your self-hosted apps. The AI acts as an experienced server and Docker specialist: it looks at how your app really runs, including mounted folders and volumes, asks you questions with suggested answers, and then sets up the scripts.

It handles Docker Compose apps, `docker run` or Portainer containers, and systemd services. It works with agents that can run commands (such as GitHub Copilot in VS Code over SSH) and with chat bots (such as Claude or Gemini).

## Contents

- [What you get](#what-you-get)
- [Requirements](#requirements)
- [Install](#install)
- [Using the skill](#using-the-skill)
- [Arguments of the generated scripts](#arguments-of-the-generated-scripts)
- [Arguments of discover.sh](#arguments-of-discoversh)
- [Settings in backup.conf](#settings-in-backupconf)
- [Use it without an AI](#use-it-without-an-ai)
- [Know the limits](#know-the-limits)
- [Tested](#tested)
- [Files](#files)

## What you get

```
~/backups/<app>/
├── data_backup.sh     back up the app's data
├── data_restore.sh    restore the data
├── app_backup.sh      back up the app and configuration, without data
├── app_restore.sh     restore app and data, latest backups by default
├── app_setup.sh       brand-new install, prompting with defaults
├── readme.md          what each script does, how and when to use it
├── backup.conf        settings all the scripts read
├── app_archives/
├── data_archives/
└── logs/
```

Defaults: archives are named `<app>_data_YYYYMMDD_HHMM.tar.gz` and `<app>_app_YYYYMMDD_HHMM.tar.gz`, and the last 2 of each are kept. A restore lists them and asks which one; press Enter for the latest. Media libraries are never backed up. Data is archived only when under 50MB; larger data is reported with its size so you can mirror or sync it to an external drive yourself.

## Requirements

On the server: Linux with `bash`, `sudo`, `rsync` and GNU tools (a standard distribution, not BusyBox or macOS). For container apps, Docker with `docker compose` (v2). systemd services need `systemctl`.

## Install

| Where you chat | How |
|---|---|
| GitHub Copilot in VS Code | Copy the `backupme` folder to `.copilot/skills/` in your home folder, on the machine where the agent runs. Start a new chat. |
| Claude (claude.ai) | Zip the `backupme` folder and upload it under Settings, Capabilities, Skills. |
| Claude Code | Copy the folder to `~/.claude/skills/`. |
| Gemini | Create a Gem: paste `SKILL.md` as its instructions and add `references/script-guide.md` as knowledge. |

For chat bots, also copy `scripts/` and `templates/` to your server, since the bot cannot do it:

```bash
scp -r backupme/scripts backupme/templates user@server:~/backupme/
```

## Using the skill

```
/backupme [keywords] [app]
```

The app is a Compose project, container or service name. Without one, the AI lists the apps on the server and asks. Keywords can be combined.

| Keyword | What it does |
|---|---|
| `help` | Lists all keywords with examples, then stops. Nothing is surveyed or written. |
| `new` | Creates the scripts for an app. This is the default. |
| `discover` | Surveys the app and reports how it is set up. Writes nothing. |
| `layout` | Suggests a better folder layout. Moves nothing. |
| `update` | Surveys again after the app changed and updates what differs. |
| `review` | Checks existing scripts against the running app and asks before editing. |
| `test` | Tests the scripts on a `<app>_test` copy, then deletes the copy. |
| `data` | Limits the work to the data scripts. |
| `app` | Limits the work to the app scripts. |
| `setup` | Limits the work to `app_setup.sh`. |
| `quick` | Takes the suggested answers and asks only what has no safe suggestion. |
| `agent` | Forces agent mode: the AI runs the commands. |
| `chat` | Forces chat mode: you run the commands and paste the results. |

The files the chosen scripts depend on are always included, for example `data_backup.sh`.

Examples:

```
/backupme help
/backupme myapp
/backupme discover myapp
/backupme update data myapp
/backupme quick test myapp
```

If your tool has no slash commands, just ask in words, for example "use backupme to review the scripts for myapp".

### The questions you will be asked

Each comes with a suggestion, and you can always type your own answer:

- Folder layout: keep it, or move apps to `~/dockers/<app>` or `~/applications/<app>` later.
- For every mounted folder or volume except media libraries: data, configuration or leave out.
- What to do if the data is 50MB or more.
- Where the date goes in file names.
- How many copies to keep and the size limit.
- Where a fresh install comes from, and which settings `app_setup.sh` asks for.

## Arguments of the generated scripts

Run them from `~/backups/<app>/`. All of them use `sudo` themselves.

| Argument | Short | Scripts | What it does |
|---|---|---|---|
| `--help` | `-h` | all five | Shows what the script does and its arguments, then exits. No `sudo`, no changes. |
| `--dry-run` | `-n` | all five | Prints the plan and changes nothing. A log file is still written. |
| `--yes` | `-y` | all five | Does not ask "Continue?". Restores take the latest archives, and `app_setup.sh` takes every default (it stops if a password or key has none). |
| `--file ARCHIVE` | | `data_restore.sh` | Restores this data archive without showing the list. |
| `--app-file ARCHIVE` | | `app_restore.sh` | Uses this app archive without asking. |
| `--data-file ARCHIVE` | | `app_restore.sh` | Uses this data archive without asking. |

`ARCHIVE` is a file name in the matching archives folder, or a path.

Without these options, the restore scripts list the archives and ask:

```
Available data archives:
  1) myapp_data_20260102_0930.tar.gz  2.1MB  <- latest
  2) myapp_data_20260101_0930.tar.gz  2.0MB
Which data archive? [1]:
```

`app_setup.sh` prompts for each setting, including passwords, keys, tokens and ports. Secrets are hidden as you type and are never generated for you.

```bash
./data_backup.sh --help
./data_backup.sh --dry-run        # check the size and the plan
./app_backup.sh --yes
./data_restore.sh --file myapp_data_20260101_0930.tar.gz
./app_setup.sh --dry-run          # see the settings and defaults
```

Exit codes: `0` done, `1` error or cancelled, `3` data too large to archive (`data_backup.sh`), `130` interrupted.

Be careful with `--yes` on the restore and setup scripts: it skips the only question before files are overwritten.

## Arguments of discover.sh

`discover.sh` is the read-only survey. It changes nothing and masks sensitive values. A mount whose folder is named like a media library (`media`, `music`, `movies`, `films`, `tv`, `series`, `video`, `videos`, `photo`, `photos`, `pictures`) is marked `MEDIA LIBRARY: leave out` and is not counted in the data size.

```
discover.sh [options] <app>
discover.sh --list
```

| Argument | What it does |
|---|---|
| `-h`, `--help` | Shows the help. |
| `-l`, `--list` | Lists Compose projects, other containers and local services. |
| `--no-size` | Skips measuring folder sizes. |
| `--limit MB` | Size limit used in the report (default 50). |
| `--apps-dir DIR` | Where app folders are (default `$HOME`). |
| `--appdata-dir DIR` | Where app data folders are (default `$HOME/appdata`). |
| `--backups-dir DIR` | Where backup folders are (default `$HOME/backups`). |

## Settings in backup.conf

| Setting | Meaning |
|---|---|
| `APP` | Name used in archive names |
| `APP_TYPE` | `compose`, `container` or `systemd` |
| `APP_DIR` | App folder |
| `PROJECT`, `COMPOSE_FILES` | Compose project name and files |
| `CONTAINERS`, `UNITS` | What to stop and start for `container` and `systemd` apps |
| `DATA_PATHS`, `DATA_VOLUMES` | The data |
| `DATA_EXCLUDES`, `APP_EXCLUDES` | What to leave out |
| `CONFIG_PATHS` | Configuration outside the app folder |
| `NETWORKS` | External Docker networks to create on restore |
| `DATA_LIMIT_MB`, `KEEP` | Size limit and copies kept |
| `NAME_FORMAT` | Archive name, built from `{app}`, `{kind}` and `{date}` |

Use full paths.

## Use it without an AI

1. Copy `templates/` to `~/backups/<app>/` and run `chmod +x *.sh`.
2. Run `discover.sh <app>` and fill in `backup.conf` using [references/script-guide.md](references/script-guide.md).
3. Edit the marked block in `app_setup.sh`, and fill in `readme.md`.
4. Run `./data_backup.sh --dry-run`.
5. Test on a copy before you rely on it.

## Know the limits

- Backups are manual and **not encrypted**. Archives hold passwords and keys.
- Media libraries are **not backed up**. Protect them separately. They are spotted by folder name, so check the survey: a library with another name can be missed.
- Archives are on the same disk as the app. Copy `~/backups` to another drive.
- A restore removes files that are not in the archive. It does not keep the old version.
- `app_setup.sh` warns when the app folder is not empty, but does not refuse to overwrite it.
- For `docker run` apps, `app_restore.sh` reuses a container that still exists and recreates it only if it is gone.
- Published images are downloaded again on restore and may be newer.
- A database copied as files needs the same major version to open.
- Chat bots cannot check anything themselves; read what they give you and use `--dry-run` first.

## Tested

The templates were tested on a Raspberry Pi 5 (Debian 13, Docker 29, Compose v5) with throwaway Compose, `docker run` and systemd apps: back up, restore, choosing an older or the latest archive, restore onto a removed app, new install, size limit, keeping 2, a failed run and a dropped SSH session. Media detection in `discover.sh` was tested too.

Not tested: a real app with a database, Portainer stacks, and use from Claude or Gemini. Test each app on a copy before you rely on its backups.

## Files

| File | Purpose |
|---|---|
| `SKILL.md` | The instructions the AI follows |
| `references/script-guide.md` | How to fill in the templates and how the scripts work |
| `templates/` | The generic scripts, `backup.conf` and the per-app `readme.md` |
| `scripts/discover.sh` | Read-only survey of an app |
| `README.md` | This file |
