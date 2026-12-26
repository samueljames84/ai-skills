# Script guide

How to turn the templates into the scripts for one app, and how they work.

## Contents

1. [What you edit](#what-you-edit)
2. [Fill in backup.conf](#fill-in-backupconf)
3. [Fill in app_setup.sh](#fill-in-app_setupsh)
4. [Fill in readme.md](#fill-in-readmemd)
5. [How the scripts work](#how-the-scripts-work)
6. [Special cases](#special-cases)
7. [Changing a script](#changing-a-script)

## What you edit

Copy everything in `templates/` to `~/backups/<app>/`, then `chmod +x *.sh`.

| File | Edit per app? |
|---|---|
| `backup.conf` | Yes, all of it |
| `app_setup.sh` | Only `questions` and `install_app` in the marked block |
| `readme.md` | Yes, replace every `{{...}}` |
| `data_backup.sh`, `data_restore.sh`, `app_backup.sh`, `app_restore.sh` | No. They read `backup.conf` |

Source dependencies: every script loads `data_backup.sh` (shared functions). `app_restore.sh` also loads `data_restore.sh` and `app_backup.sh`. When asked for only some scripts, include what they load.

In chat mode the user can copy the templates from the skill's folder to the server, so you only write `backup.conf`, the `app_setup.sh` block and `readme.md`. Do not retype the other scripts from memory.

## Fill in backup.conf

From the `discover.sh` report:

| Report shows | Setting |
|---|---|
| `type: Docker Compose (project X)` | `APP_TYPE="compose"`, `PROJECT="X"` |
| `type: standalone container` | `APP_TYPE="container"`, `CONTAINERS=(...)`, `APP_DIR` (see [Special cases](#special-cases)) |
| `type: systemd service` | `APP_TYPE="systemd"`, `UNITS=(...)` |
| `app folder:` | `APP_DIR` |
| Compose files with other names, or more than one | `COMPOSE_FILES=("/full/path" ...)` |
| A mount chosen as data | `DATA_PATHS` |
| A volume chosen as data | `DATA_VOLUMES` (the volume name, not its path) |
| `MEDIA LIBRARY: leave out` | Do not list it. If it is inside a data or app folder, add it to `DATA_EXCLUDES` or `APP_EXCLUDES` |
| Logs or caches inside data | `DATA_EXCLUDES` |
| Unit file, reverse proxy site, host config the user wants kept | `CONFIG_PATHS` |
| Folder in the app folder that is neither app nor data (downloads, media, `node_modules/`) | `APP_EXCLUDES` |
| A network marked `external: true` | `NETWORKS` |

Rules:

- Full paths only. The scripts run under `sudo`, so `$HOME` and `~` can point to the wrong place.
- A path may not be a whole home folder, a system folder, the backup folder, or contain the whole app folder.
- Do not list a path inside another listed path.
- `APP_EXCLUDES` and `DATA_EXCLUDES` are rsync patterns: `"cache/"` matches that folder at any depth, `"/cache/"` only at the top. Excluded items are neither backed up nor deleted on restore.
- A shared folder mounted inside a data path must be excluded, or a restore rewrites what other apps use.
- List database folders whole. A single SQLite file can leave `-wal` and `-shm` files that do not match a restored database, so prefer its folder.
- If `app_setup.sh` asks for a data folder, write the path as `"$(env_value NAME /default/path)"` with the same `NAME`, so backups follow the answer.

## Fill in app_setup.sh

`questions` has one `ask` line per setting the app needs:

```bash
ask NAME "Question" "default" TYPE
```

| Type | Accepts |
|---|---|
| `text` | Anything, not empty |
| `port` | 1 to 65535; warns if in use |
| `dir` | A full path to a specific folder |
| `secret` | Hidden input, not empty |
| `optional` | May be empty |

Prompt the user for every port, user name, password, key, token and volume path. Secrets are always typed by the user: use `secret` with an empty default, and never generate one. Give a default wherever one is safe, so Enter works. Never put a real password or key from the running app in the script.

`install_app` creates the files:

- **Published image:** write the Compose file in a quoted heredoc (`<<'EOF'`) using `${NAME}` for each setting. Compose fills them from `.env`, which the script writes afterwards. Start from the app's real Compose file and replace literal secrets, ports and paths.
- **Built from source:** `git clone <url> "$APP_DIR"`, then `chown -R "$OWNER" "$APP_DIR"`. Cloning needs an empty folder, so skip it if the source is already there. Without a Git URL, the source must be in place first; say so in the readme.
- **systemd:** install the packages, create the program and the unit file in `/etc/systemd/system/`, matching `UNITS`.

Create each data folder with `make_dir`, and `chown` it to the user ID the container runs as (`PUID:PGID`) when it needs one.

## Fill in readme.md

Replace every `{{...}}` with facts from the survey and the user's answers. Say plainly what is **not** backed up and how it should be protected. Fill "Tested" only after testing.

If the user chose another name format or limit, change those lines too.

## How the scripts work

Common to all:

1. `--help` answers without `sudo`; everything else re-runs under `sudo`.
2. `backup.conf` is read and checked. Unsafe paths stop the script.
3. Output is also written to `logs/`.
4. The plan is printed. `--dry-run` stops here; otherwise it asks, unless `--yes`.
5. Temporary copies go in a `.work.*` folder that is removed on exit.

Stopping: only parts that are running are stopped (`docker compose stop`, `docker stop` or `systemctl stop`), and only those are started again. The exception is `data_restore.sh`: if nothing was running, for example after a failed restore, it starts the whole app. An interrupted backup, including a dropped SSH session, still restarts the app. A failed restore leaves it stopped, so a half-restored database is not opened.

| Script | Order of work |
|---|---|
| `data_backup.sh` | Measure (`rsync` dry run) → refuse with exit 3 at or over the limit → stop → copy → start → compress → remove old archives |
| `data_restore.sh` | List archives and ask (Enter = latest) → unpack → stop → `rsync --delete` into each path and volume → start |
| `app_backup.sh` | Copy app folder without data and excludes, plus `CONFIG_PATHS` → compress → remove old archives |
| `app_restore.sh` | Ask for both archives → unpack → stop → restore app and configuration → create networks, containers and volumes → restore data → start |
| `app_setup.sh` | Ask → confirm → `install_app` → write `.env` → `docker compose up -d --build` |

Archives are `.tar.gz` with numeric owners, readable only by their owner. Paths are saved by position with a list (`paths.list`, `config.list`), so data still restores after a folder is moved if its name is unchanged.

The newest archive is found by name. This works because the date is fixed-width and is the only part that changes, wherever `NAME_FORMAT` puts it. Archives made under an earlier format are ignored.

## Special cases

**`docker run` or Portainer containers.** Write `compose.yaml` in the app folder (create `~/<app>/` and set `APP_DIR` to it, so `app_backup.sh` saves it) that reproduces the container: image, name (`container_name`), ports, environment (values in a `.env` beside it), volumes, network and restart policy. Declare existing volumes with `name:` so the same volume is used. It is only used to restore on a machine where the containers are gone. Ask the user to save a copy of a Portainer stack from its web editor if the file is not readable.

**systemd service.** `APP_DIR` may be empty. Put the unit file, override folder, environment file and program files in `CONFIG_PATHS`, and state folders in `DATA_PATHS`. The service user must exist before a restore on a new machine; say so in the readme.

**Container and service with the same name.** Pick one per backup folder. Use a second folder for the other.

**Anonymous volumes.** Their names change when recreated. Ask the user to name them in the Compose file before relying on backups.

**Databases.** Stopping the app first makes a file copy consistent, but it only opens with the same major version. Recommend a fixed major tag such as `postgres:16`, not `latest`.

**Data at or over the limit.** The data scripts still serve once logs or caches are excluded. Otherwise tell the user to mirror or sync the folders to an external drive with the app stopped, and write the exact paths in the readme.

## Changing a script

Prefer a setting over a code change. If an app needs extra steps, add them to its copy only, keep `--dry-run` free of side effects, keep restarts in the cleanup path, run `bash -n`, and test again on a `_test` copy.
