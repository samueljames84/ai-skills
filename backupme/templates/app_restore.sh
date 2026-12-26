#!/usr/bin/env bash
# app_restore.sh - restore the app and its data from the latest backups.
here=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")
# shellcheck source=data_restore.sh
source "$here/data_restore.sh"
# shellcheck source=app_backup.sh
source "$here/app_backup.sh"

usage() {
  cat <<'EOF'
Usage: ./app_restore.sh [--app-file A] [--data-file D] [--dry-run] [--yes] [--help]

Restores the app folder and configuration, recreates the containers (or reloads
systemd), restores the data, and starts the app. It lists the app and data
archives and asks which to use; press Enter for the latest.
Files in the app folder that are not in the backup are removed; data and
APP_EXCLUDES are not touched by the app step.

  --app-file A   use this app archive without asking (name or path)
  --data-file D  use this data archive without asking (name or path)
  -n, --dry-run  show what would happen, change nothing
  -y, --yes      take the latest archives and do not ask for confirmation
  -h, --help     show this help
EOF
}

APP_FILE="" DATA_FILE=""
parse_extra() {
  case $1 in
    --app-file) (($# > 1)) || die "--app-file needs a value"; APP_FILE=$2 EXTRA=2 ;;
    --data-file) (($# > 1)) || die "--data-file needs a value"; DATA_FILE=$2 EXTRA=2 ;;
    *) return 1 ;;
  esac
}

# True for a "docker run" app whose original containers still exist
originals_exist() {
  [[ $APP_TYPE == container ]] && docker container inspect "${CONTAINERS[@]}" >/dev/null 2>&1
}

app_restore_main() {
  start "$@"
  local app_archive data_archive i n p current_data=()
  if [[ -n $APP_FILE ]]; then
    app_archive=$(find_archive app "$APP_FILE")
  else
    choose_archive app
    app_archive=$CHOSEN
  fi
  [[ -n $app_archive ]] || die "no app archive in $DIR/app_archives"
  if [[ -n $DATA_FILE ]]; then
    data_archive=$(find_archive data "$DATA_FILE")
  else
    choose_archive data
    data_archive=$CHOSEN
  fi

  info "App archive:  ${app_archive##*/}"
  info "Data archive: $([[ -n $data_archive ]] && echo "${data_archive##*/}" || echo "none; data is left as it is")"
  info "This replaces ${APP_DIR:-the configuration} ${CONFIG_PATHS[*]}"
  end_if_dry_run
  confirm

  new_work_dir
  unpack "$app_archive" "$WORK/app"
  if [[ -n $data_archive ]]; then unpack "$data_archive" "$WORK/data"; fi

  # Read the settings again with the backed-up .env, and protect old and new data paths.
  current_data=("${DATA_PATHS[@]}")
  if [[ -f $WORK/app/app/.env ]]; then ENV_FILE=$WORK/app/app/.env load_conf; fi

  stop_app
  RESTORING=1

  if [[ -n $APP_DIR && -d $WORK/app/app ]]; then
    info "Restoring $APP_DIR"
    app_excludes "$APP_DIR" "${current_data[@]}"
    mirror "$WORK/app/app" "$APP_DIR" --delete "${EXCLUDES[@]}"
  fi
  for i in "${!CONFIG_PATHS[@]}"; do
    p=${CONFIG_PATHS[i]}
    if n=$(staged_index "$WORK/app/config.list" "$p" "$i"); then
      info "Restoring $p"
      app_excludes "$p" "${current_data[@]}"
      mirror "$WORK/app/config/$n" "$p" --delete "${EXCLUDES[@]}"
    else
      warn "not in the archive, left as it is: $p"
    fi
  done

  if [[ $APP_TYPE == systemd ]]; then
    systemctl daemon-reload
  else
    create_networks
    if ! originals_exist; then
      info "Creating containers (images are pulled or built if needed)"
      compose up --no-start --build
    fi
  fi

  if [[ -n $data_archive ]]; then apply_data "$WORK/data"; fi
  RESTORING=0
  STOPPED=()

  info "Starting the app"
  if [[ $APP_TYPE == systemd ]]; then
    systemctl enable --now "${UNITS[@]}"
  elif originals_exist; then
    docker start "${CONTAINERS[@]}" >/dev/null
  else
    compose up -d
  fi
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then app_restore_main "$@"; fi
