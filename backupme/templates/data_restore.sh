#!/usr/bin/env bash
# data_restore.sh - restore the app's data, from the latest archive by default.
# shellcheck source=data_backup.sh
source "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/data_backup.sh"

usage() {
  cat <<'EOF'
Usage: ./data_restore.sh [--file ARCHIVE] [--dry-run] [--yes] [--help]

Replaces the app's current data with a data archive. It lists the archives and
asks which one; press Enter for the latest.
Files that are not in the archive are removed; DATA_EXCLUDES are left alone.
The app is stopped, restored, then started again.

  --file ARCHIVE  restore this archive without asking (name or path)
  -n, --dry-run   show what would happen, change nothing
  -y, --yes       take the latest archive and do not ask for confirmation
  -h, --help      show this help
EOF
}

FILE=
parse_extra() {
  case $1 in
    --file) (($# > 1)) || die "--file needs a value"; FILE=$2 EXTRA=2 ;;
    *) return 1 ;;
  esac
}

# apply_data STAGE: put an unpacked data archive back in place
apply_data() {
  local stage=$1 i n p v target restored=0
  data_excludes
  for i in "${!DATA_PATHS[@]}"; do
    p=${DATA_PATHS[i]}
    if n=$(staged_index "$stage/paths.list" "$p" "$i") && [[ -e $stage/paths/$n ]]; then
      info "Restoring $p"
      mirror "$stage/paths/$n" "$p" --delete "${EXCLUDES[@]}"
      restored=1
    else
      warn "not in the archive, left as it is: $p"
    fi
  done
  for v in "${DATA_VOLUMES[@]}"; do
    if [[ -e $stage/volumes/$v ]]; then
      target=$(volume_path "$v") || die "Docker volume $v does not exist. Run app_restore.sh first."
      info "Restoring volume $v"
      mirror "$stage/volumes/$v" "$target" --delete "${EXCLUDES[@]}"
      restored=1
    else
      warn "not in the archive, left as it is: volume $v"
    fi
  done
  ((restored)) || die "nothing in the archive matches backup.conf"
}

# A restore ends with the app running, even if an earlier failed one left it stopped.
start_all() {
  if ((${#STOPPED[@]})); then
    start_app
    return
  fi
  info "Starting the app"
  case $APP_TYPE in
    compose) project start ;;
    container) docker start "${CONTAINERS[@]}" >/dev/null ;;
    systemd) systemctl start "${UNITS[@]}" ;;
  esac
}

data_restore_main() {
  start "$@"
  local archive v
  if [[ -n $FILE ]]; then
    archive=$(find_archive data "$FILE")
  else
    choose_archive data
    archive=$CHOSEN
  fi
  [[ -n $archive ]] || die "no data archive in $DIR/data_archives"
  for v in "${DATA_VOLUMES[@]}"; do
    volume_path "$v" >/dev/null || die "Docker volume $v does not exist. Run app_restore.sh first."
  done

  info "Archive: ${archive##*/}"
  info "This replaces the current data in: ${DATA_PATHS[*]} ${DATA_VOLUMES[*]}"
  end_if_dry_run
  confirm

  new_work_dir
  unpack "$archive" "$WORK/data"
  stop_app
  RESTORING=1
  apply_data "$WORK/data"
  RESTORING=0
  start_all
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then data_restore_main "$@"; fi
