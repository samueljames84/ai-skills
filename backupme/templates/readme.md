# {{APP}}: backup and setup scripts

{{ONE_LINE_DESCRIPTION}}

| Item | Value |
|---|---|
| App type | {{compose / container / systemd}} |
| App folder | `{{APP_DIR}}` |
| Data | {{each data path and volume, with its size today}} |
| Also saved as configuration | {{CONFIG_PATHS, or "none"}} |
| Not backed up | {{shared folders, media, logs, caches, and how each is protected}} |
| Ports | {{ports}} |

## Before you start

- Run the scripts from this folder. They use `sudo`.
- Backups are **not automatic**. Run them yourself, at least before every update.
- Archives contain passwords and keys and are **not encrypted**. Copy this folder to another drive: a backup on the same disk does not survive a disk failure.
- Every script accepts `--help`, `--dry-run` and `--yes`, and writes to `logs/`.

## Which script do I need?

| Situation | Run |
|---|---|
| Regular backup, or before an update | `./app_backup.sh` then `./data_backup.sh` |
| Data is wrong or lost | `./data_restore.sh` |
| App is broken, or moving to a new machine | `./app_restore.sh` |
| New install, no backup at all | `./app_setup.sh` |

## data_backup.sh

Saves the data to `data_archives/`, keeping the last {{KEEP}}. It measures the size first; at or over {{DATA_LIMIT_MB}}MB it stops without changing anything and shows the size, and you mirror or sync the listed folders to an external drive yourself. The app is stopped while copying and then started.

## data_restore.sh

Replaces the current data with an archive. It lists the archives and asks which one; press Enter for the latest. Files added since that backup are removed, so back up first if unsure.

## app_backup.sh

Saves the app folder and configuration to `app_archives/`, without data, keeping the last {{KEEP}}. Images are not saved: published images are downloaded again (possibly a newer version) and local ones are built from the saved source.

## app_restore.sh

Restores the app and then the data. It asks which app and data archive to use; press Enter for the latest. On a new machine: install Docker and `rsync`, copy this whole folder to the same path, check the paths in `backup.conf`, then run it. If there is no data archive (large data), it restores the app only; copy the data back from your external drive with the app stopped.

A database restored from raw files needs the same major database version. {{Name the database image tag to keep, or delete this line.}}

## app_setup.sh

Installs a brand-new copy. It asks for {{list the settings}}. Press Enter to accept the value in brackets.

## Settings

Everything is in `backup.conf`. Change it when you move the app, add a data folder or rename a container, then check with `./data_backup.sh --dry-run`.

## Keep the files together

`data_backup.sh` also holds the functions the other scripts use. `app_restore.sh` needs `data_restore.sh` and `app_backup.sh` too.

## Tested

{{date, what was tested on the _test copy, and what was not}}
