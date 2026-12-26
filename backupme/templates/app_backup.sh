#!/usr/bin/env bash
# app_backup.sh - back up the app and its configuration, without data.
# shellcheck source=data_backup.sh
source "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/data_backup.sh"

usage() {
  cat <<'EOF'
Usage: ./app_backup.sh [--dry-run] [--yes] [--help]

Saves the app folder and CONFIG_PATHS to app_archives/. Data (DATA_PATHS,
Docker volumes) and APP_EXCLUDES are left out. Images are not saved; for
locally built images the source in the app folder is what gets kept.
The app keeps running.

  -n, --dry-run  show what would happen, change nothing
  -y, --yes      do not ask for confirmation
  -h, --help     show this help
EOF
}

# app_excludes BASE [MORE-DATA-PATHS]: sets EXCLUDES for copying BASE
app_excludes() {
  local base=$1 p
  shift
  EXCLUDES=()
  if [[ $base == "$APP_DIR" ]]; then
    for p in "${APP_EXCLUDES[@]}"; do EXCLUDES+=(--exclude="$p"); done
  fi
  for p in "${DATA_PATHS[@]}" "$@" "$DIR"; do
    if [[ $p == "$base"/* ]]; then EXCLUDES+=(--exclude="/${p#"$base"/}"); fi
  done
}

app_backup_main() {
  start "$@"
  local p i
  if [[ -n $APP_DIR ]]; then [[ -d $APP_DIR ]] || die "app folder not found: $APP_DIR"; fi
  for p in "${CONFIG_PATHS[@]}"; do [[ -e $p ]] || die "config path not found: $p"; done
  [[ -n $APP_DIR ]] || ((${#CONFIG_PATHS[@]})) || die "nothing to back up: set APP_DIR or CONFIG_PATHS"

  info "App folder: ${APP_DIR:-none}"
  if [[ -n $APP_DIR ]]; then
    app_excludes "$APP_DIR"
    echo "    size without data: $(human "$(size_of "$APP_DIR")")"
    if ((${#EXCLUDES[@]})); then echo "    left out: ${EXCLUDES[*]#--exclude=}"; fi
  fi
  if ((${#CONFIG_PATHS[@]})); then info "Also: ${CONFIG_PATHS[*]}"; fi
  info "Plan: save $(archive_name app YYYYMMDD_HHMM), keep $KEEP."
  end_if_dry_run
  confirm

  new_work_dir
  : >"$WORK/config.list"
  mkdir "$WORK/config"
  if [[ -n $APP_DIR ]]; then
    app_excludes "$APP_DIR"
    mirror "$APP_DIR" "$WORK/app" "${EXCLUDES[@]}"
  fi
  for i in "${!CONFIG_PATHS[@]}"; do
    p=${CONFIG_PATHS[i]}
    printf '%s\t%s\n' "$i" "$p" >>"$WORK/config.list"
    app_excludes "$p"
    mirror "$p" "$WORK/config/$i" "${EXCLUDES[@]}"
  done
  pack "$WORK" app
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then app_backup_main "$@"; fi
