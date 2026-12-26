#!/usr/bin/env bash
# app_setup.sh - brand-new install, for when there is no backup of anything.
# shellcheck source=data_backup.sh
source "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/data_backup.sh"

usage() {
  cat <<'EOF'
Usage: ./app_setup.sh [--dry-run] [--yes] [--help]

Installs a new copy of the app. It asks for each setting; press Enter to take
the value in [brackets]. The answers go into the app's .env file.

  -n, --dry-run  show the settings and defaults, change nothing
  -y, --yes      take every default and do not ask for confirmation
  -h, --help     show this help
EOF
}

# ===================== EDIT FOR EACH APP ===================================

# ask NAME "Question" "default" TYPE    TYPE = text | port | dir | secret | optional
# Prompt for every user name, password, key, token, port and volume path.
questions() {
  ask HTTP_PORT "Web port" 8080 port
  ask DATA_DIR "Data folder" "${DATA_PATHS[0]:-$APP_DIR/data}" dir
  # ask ADMIN_USER "Admin user name" admin text
  # ask ADMIN_PASSWORD "Admin password" "" secret
  # ask SECRET_KEY "Secret key" "" secret
  # ask API_TOKEN "API token" "" secret
}

# Create the app's files. $APP_DIR exists; every answer is a variable here.
# For a source-built app use: git clone URL "$APP_DIR"; chown -R "$OWNER" "$APP_DIR"
install_app() {
  cat >"$APP_DIR/docker-compose.yml" <<'EOF'
services:
  web:
    image: nginx:alpine
    restart: unless-stopped
    ports:
      - "${HTTP_PORT}:80"
    volumes:
      - "${DATA_DIR}:/usr/share/nginx/html"
EOF
  chown "$OWNER" "$APP_DIR/docker-compose.yml"
  make_dir "$DATA_DIR"
}

# ===========================================================================

SETTINGS=()

check_answer() {
  local type=$1 value=$2
  if [[ -z $value ]]; then
    [[ $type == optional ]] && return 0
    echo "a value is required"
    return 1
  fi
  if [[ $value == *\'* ]]; then echo "a single quote is not allowed"; return 1; fi
  case $type in
    port)
      if ! [[ $value =~ ^[1-9][0-9]{0,4}$ ]] || ((value > 65535)); then echo "enter a port from 1 to 65535"; return 1; fi
      ;;
    dir)
      if ! (check_path "$value") >/dev/null 2>&1; then echo "enter a full path to a specific folder"; return 1; fi
      ;;
  esac
}

ask() {
  local name=$1 question=$2 default=$3 type=$4 value="" problem
  SETTINGS+=("$name")
  if ((DRY_RUN)); then
    if [[ $type == secret && -n $default ]]; then default='********'; fi
    echo "    $question ($name) [${default}]"
    printf -v "$name" '%s' "$default"
    return 0
  fi
  while true; do
    if ((YES)); then
      value=
    elif [[ $type == secret ]]; then
      read -r -s -p "$question${default:+ [Enter for the default]}: " value || die "no answer for $name"
      echo
    else
      read -r -p "$question${default:+ [$default]}: " value || die "no answer for $name"
    fi
    value=${value:-$default}
    if problem=$(check_answer "$type" "$value"); then break; fi
    if ((YES)); then die "$name: $problem (run without --yes)"; fi
    echo "  $problem"
  done
  if [[ $type == port && -n $(ss -Hltn "sport = :$value") ]]; then warn "port $value is already in use"; fi
  printf -v "$name" '%s' "$value"
}

write_env() {
  local file=$APP_DIR/.env name
  (
    umask 077
    for name in "${SETTINGS[@]}"; do printf "%s='%s'\n" "$name" "${!name}"; done >"$file"
  )
  chown "$OWNER" "$file"
}

app_setup_main() {
  start "$@"
  [[ $APP_TYPE == systemd || -n $APP_DIR ]] || die "APP_DIR is required"
  if [[ -n $APP_DIR && -n $(ls -A "$APP_DIR" 2>/dev/null) ]]; then
    warn "$APP_DIR is not empty. Setup overwrites the app's Compose file and .env."
  fi

  info "Settings:"
  questions
  info "Plan: install $APP in ${APP_DIR:-the system} and start it."
  end_if_dry_run
  confirm

  if [[ -n $APP_DIR ]]; then make_dir "$APP_DIR"; fi
  install_app
  if [[ -n $APP_DIR ]]; then write_env; fi

  if [[ $APP_TYPE == systemd ]]; then
    systemctl daemon-reload
    systemctl enable --now "${UNITS[@]}"
  else
    load_conf
    create_networks
    compose up -d --build
    compose ps
  fi
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then app_setup_main "$@"; fi
