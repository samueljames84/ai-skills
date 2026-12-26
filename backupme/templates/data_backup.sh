#!/usr/bin/env bash
# data_backup.sh - back up the app's data.
# It also holds the functions the other scripts share, so keep them together.
set -euo pipefail
export LC_ALL=C

# ---------------------------------------------------------------- shared

die() { echo "ERROR: $*" >&2; exit 1; }
info() { echo "==> $*"; }
warn() { echo "WARNING: $*" >&2; }
human() { numfmt --to=iec --suffix=B "$1"; }

# Scripts with more options override this and set EXTRA to the words used.
parse_extra() { return 1; }

start() {
  SELF=$(readlink -f "$0")
  DIR=$(dirname "$SELF")
  SCRIPT=$(basename "$SELF" .sh)
  DRY_RUN=0 YES=0 STOPPED=() WORK="" RESTORING=0
  local args=("$@")
  while (($#)); do
    case $1 in
      -h | --help) usage; exit 0 ;;
      -n | --dry-run) DRY_RUN=1 ;;
      -y | --yes) YES=1 ;;
      *) parse_extra "$@" || die "unknown option: $1 (see --help)"; shift $((EXTRA - 1)) ;;
    esac
    shift
  done
  if ((EUID != 0)); then exec sudo -- bash "$SELF" "${args[@]}"; fi

  load_conf
  OWNER=$(stat -c %u:%g "$DIR")
  mkdir -p "$DIR/logs" "$DIR/data_archives" "$DIR/app_archives"
  LOG="$DIR/logs/${SCRIPT}_$(date +%Y%m%d_%H%M%S).log"
  # tee ignores hang-ups, so a dropped SSH session cannot stop the cleanup.
  exec > >(trap '' HUP INT TERM PIPE; exec tee -a "$LOG") 2>&1
  trap cleanup EXIT
  trap 'exit 130' HUP INT TERM
  info "$SCRIPT for $APP, $(date '+%Y-%m-%d %H:%M')"
}

cleanup() {
  local status=$?
  set +e
  trap - EXIT
  trap '' HUP INT TERM PIPE
  if ((RESTORING)); then
    warn "Restore did not finish. The app is left stopped; fix the cause and run it again."
  else
    start_app || warn "Could not restart the app. Start it by hand."
  fi
  if [[ -n $WORK ]]; then rm -rf -- "$WORK"; fi
  chown -R "$OWNER" "$DIR/logs" "$DIR/data_archives" "$DIR/app_archives"
  if ((status)); then echo "FAILED (exit $status). Log: $LOG"; else echo "Done. Log: $LOG"; fi
}

# env_value NAME DEFAULT: read one setting from the app's .env
env_value() {
  local file=${ENV_FILE:-${APP_DIR:-}/.env} value=
  if [[ -r $file ]]; then value=$(sed -n "s/^$1=//p" "$file" | tail -n 1); fi
  value=${value%$'\r'}
  value=${value#[\"\']}
  value=${value%[\"\']}
  echo "${value:-${2:-}}"
}

inside() { [[ $1 == "$2" || $1 == "$2"/* ]]; }

check_path() {
  [[ $1 == /* && $1 != */ && $1 != */../* && $1 != */.. ]] || die "not a clean full path: $1"
  case $1 in
    /bin | /bin/* | /boot | /boot/* | /dev | /dev/* | /proc | /proc/* | /sys | /sys/* | /run | /run/* | \
      /var/run | /var/run/* | /etc | /usr | /var | /var/lib | /var/lib/docker | /opt | /srv | /mnt | \
      /media | /tmp | /home | /root) die "too broad or unsafe path: $1" ;;
  esac
  if [[ $1 =~ ^/home/[^/]+$ ]]; then die "a whole home folder is not allowed: $1"; fi
}

load_conf() {
  local conf=$DIR/backup.conf p
  [[ -r $conf ]] || die "backup.conf not found in $DIR"
  if grep -q $'\r' "$conf"; then die "Windows line endings. Run: sed -i 's/\r\$//' *.sh backup.conf"; fi
  # Some of these are used only by the scripts that load this file.
  # shellcheck disable=SC2034
  {
    APP="" APP_TYPE=compose APP_DIR="" PROJECT="" COMPOSE_FILES=() CONTAINERS=() UNITS=()
    DATA_PATHS=() DATA_VOLUMES=() DATA_EXCLUDES=() CONFIG_PATHS=() APP_EXCLUDES=() NETWORKS=()
    DATA_LIMIT_MB=50 KEEP=2 NAME_FORMAT='{app}_{kind}_{date}'
  }
  # shellcheck source=/dev/null
  source "$conf"
  PROJECT=${PROJECT:-$APP}

  [[ $APP =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || die "APP is missing or has odd characters"
  [[ $APP_TYPE =~ ^(compose|container|systemd)$ ]] || die "APP_TYPE must be compose, container or systemd"
  [[ $KEEP =~ ^[1-9][0-9]*$ && $DATA_LIMIT_MB =~ ^[0-9]+$ ]] || die "KEEP and DATA_LIMIT_MB must be whole numbers"
  [[ $NAME_FORMAT == *'{kind}'* && $NAME_FORMAT == *'{date}'* ]] || die "NAME_FORMAT needs {kind} and {date}"
  if [[ $APP_TYPE == compose && -z $APP_DIR ]]; then die "APP_DIR is required"; fi
  if [[ $APP_TYPE == container ]] && ((${#CONTAINERS[@]} == 0)); then die "CONTAINERS is empty"; fi
  if [[ $APP_TYPE == systemd ]] && ((${#UNITS[@]} == 0)); then die "UNITS is empty"; fi

  if [[ -n $APP_DIR ]]; then check_path "$APP_DIR"; fi
  for p in "${DATA_PATHS[@]}"; do
    check_path "$p"
    if [[ -n $APP_DIR ]] && inside "$APP_DIR" "$p"; then die "DATA_PATHS must not contain the whole app folder: $p"; fi
    if inside "$DIR" "$p"; then die "DATA_PATHS must not contain the backup folder: $p"; fi
  done
  for p in "${CONFIG_PATHS[@]}"; do
    check_path "$p"
    if inside "$DIR" "$p"; then die "CONFIG_PATHS must not contain the backup folder: $p"; fi
  done

  command -v rsync >/dev/null || die "rsync is not installed (sudo apt install rsync)"
  if [[ $APP_TYPE != systemd ]]; then command -v docker >/dev/null || die "docker is not installed"; fi
}

confirm() {
  if ((YES)); then return 0; fi
  local answer=
  read -r -p "Continue? [y/N] " answer || die "no answer (use --yes to skip the question)"
  [[ $answer == [yY]* ]] || die "cancelled, nothing changed"
}

end_if_dry_run() {
  if ((DRY_RUN)); then info "Dry run: nothing was changed."; exit 0; fi
}

new_work_dir() { WORK=$(mktemp -d "$DIR/.work.XXXXXX"); }

# Compose without the files, so stop and start act only on the existing containers.
project() { (cd / && docker compose -p "$PROJECT" "$@"); }

# Compose with the app's files, for creating containers (restore and setup)
compose() {
  local f args=()
  for f in "${COMPOSE_FILES[@]}"; do args+=(-f "$f"); done
  (cd "${APP_DIR:-$DIR}" && docker compose -p "$PROJECT" "${args[@]}" "$@")
}

create_networks() {
  local net
  for net in "${NETWORKS[@]}"; do
    docker network inspect "$net" >/dev/null 2>&1 || docker network create "$net" >/dev/null
  done
}

running_parts() {
  local x
  case $APP_TYPE in
    compose) project ps --services --status running ;;
    container)
      for x in "${CONTAINERS[@]}"; do
        if [[ $(docker inspect -f '{{.State.Running}}' "$x" 2>/dev/null) == true ]]; then echo "$x"; fi
      done
      ;;
    systemd)
      for x in "${UNITS[@]}"; do
        if systemctl is-active --quiet "$x"; then echo "$x"; fi
      done
      ;;
  esac
}

# Stops what is running and remembers it; start_app starts only that again.
stop_app() {
  local list
  list=$(running_parts) || die "cannot check whether the app is running"
  if [[ -z $list ]]; then info "The app is not running."; return 0; fi
  mapfile -t STOPPED <<<"$list"
  info "Stopping: ${STOPPED[*]}"
  case $APP_TYPE in
    compose) project stop "${STOPPED[@]}" ;;
    container) docker stop "${STOPPED[@]}" >/dev/null ;;
    systemd) systemctl stop "${STOPPED[@]}" ;;
  esac
}

start_app() {
  ((${#STOPPED[@]})) || return 0
  info "Starting: ${STOPPED[*]}"
  case $APP_TYPE in
    compose) project start "${STOPPED[@]}" ;;
    container) docker start "${STOPPED[@]}" >/dev/null ;;
    systemd) systemctl start "${STOPPED[@]}" ;;
  esac
  STOPPED=()
}

volume_path() { docker volume inspect -f '{{.Mountpoint}}' "$1" 2>/dev/null; }

make_dir() {
  [[ -d $1 ]] && return 0
  local p=$1 new=()
  while [[ ! -d $p ]]; do new+=("$p"); p=$(dirname "$p"); done
  mkdir -p "$1"
  if [[ $1 == /home/* ]]; then chown "$OWNER" "${new[@]}"; fi
}

# mirror SOURCE TARGET [rsync options]: copy a file, or the contents of a folder
mirror() {
  local src=$1 dst=$2
  shift 2
  if [[ -d $src ]]; then
    make_dir "$dst"
    rsync -aH --numeric-ids "$@" "$src/" "$dst/"
  else
    make_dir "$(dirname "$dst")"
    rsync -aH --numeric-ids "$@" "$src" "$dst"
  fi
}

data_excludes() {
  EXCLUDES=()
  local p
  for p in "${DATA_EXCLUDES[@]}"; do EXCLUDES+=(--exclude="$p"); done
}

# Bytes that would be copied, honouring EXCLUDES
size_of() {
  local src=$1
  if [[ -d $src ]]; then src+=/; fi
  rsync -an --stats --no-human-readable "${EXCLUDES[@]}" "$src" "$DIR/.size-check/" |
    sed -n 's/^Total file size: \([0-9,]*\) bytes.*/\1/p' | tr -d ,
}

# staged_index LIST PATH POSITION: find which saved copy belongs to PATH.
# Falls back to the same position and folder name, so a moved app still restores.
staged_index() {
  local index path
  while IFS=$'\t' read -r index path; do
    if [[ $path == "$2" ]]; then echo "$index"; return 0; fi
  done <"$1"
  while IFS=$'\t' read -r index path; do
    if [[ $index == "$3" && ${path##*/} == "${2##*/}" ]]; then echo "$index"; return 0; fi
  done <"$1"
  return 1
}

archive_name() {
  local n=${NAME_FORMAT//'{app}'/$APP}
  n=${n//'{kind}'/$1}
  echo "${n//'{date}'/$2}.tar.gz"
}

# Sets ARCHIVES, oldest first
list_archives() {
  local pattern
  pattern=$(archive_name "$1" '????????_????')
  shopt -s nullglob
  # shellcheck disable=SC2206
  ARCHIVES=("$DIR/${1}_archives/"$pattern)
  shopt -u nullglob
}

# choose_archive KIND: list them and ask; Enter takes the latest.
# Sets CHOSEN, empty when there are none. --yes and --dry-run take the latest.
choose_archive() {
  local i n file answer mark
  CHOSEN=""
  list_archives "$1"
  n=${#ARCHIVES[@]}
  if ((n == 0)); then return 0; fi
  echo "Available $1 archives:"
  for ((i = 1; i <= n; i++)); do
    file=${ARCHIVES[n - i]}
    mark=""
    if ((i == 1)); then mark="  <- latest"; fi
    echo "  $i) ${file##*/}  $(human "$(stat -c %s "$file")")$mark"
  done
  answer=1
  if ((!YES && !DRY_RUN)); then
    while true; do
      read -r -p "Which $1 archive? [1]: " answer || die "no answer (use --yes to take the latest)"
      answer=${answer:-1}
      if [[ $answer =~ ^[1-9][0-9]{0,3}$ ]] && ((answer <= n)); then break; fi
      echo "  enter a number from 1 to $n"
    done
  fi
  # shellcheck disable=SC2034  # read by the restore scripts
  CHOSEN=${ARCHIVES[n - answer]}
}

# find_archive KIND NAME-OR-PATH
find_archive() {
  if [[ -f $2 ]]; then readlink -f "$2"
  elif [[ -f $DIR/${1}_archives/$2 ]]; then echo "$DIR/${1}_archives/$2"
  else die "archive not found: $2"
  fi
}

# pack STAGE KIND: write the archive, then keep only the newest KEEP
pack() {
  local out i
  out="$DIR/${2}_archives/$(archive_name "$2" "$(date +%Y%m%d_%H%M)")"
  if [[ -e $out ]]; then warn "replacing the archive made earlier this minute"; fi
  (umask 077 && tar -C "$1" --numeric-owner -czf "$out.part" .)
  mv -f "$out.part" "$out"
  info "Saved $out ($(human "$(stat -c %s "$out")"))"
  list_archives "$2"
  for ((i = 0; i < ${#ARCHIVES[@]} - KEEP; i++)); do
    info "Removing old archive ${ARCHIVES[i]##*/}"
    rm -f -- "${ARCHIVES[i]}"
  done
}

unpack() {
  mkdir -p "$2"
  tar -C "$2" --numeric-owner -xpzf "$1"
}

# ---------------------------------------------------------------- data backup

usage() {
  cat <<'EOF'
Usage: ./data_backup.sh [--dry-run] [--yes] [--help]

Backs up the app's data (DATA_PATHS and DATA_VOLUMES in backup.conf).
It checks the size first; at or over DATA_LIMIT_MB nothing is archived.
The app is stopped while the data is copied, then started again.

  -n, --dry-run  show what would happen, change nothing
  -y, --yes      do not ask for confirmation
  -h, --help     show this help

Exit codes: 0 done, 1 error, 3 data too large to archive.
EOF
}

data_backup_main() {
  start "$@"
  local sources=() keys=() labels=() p v i total=0 size
  ((${#DATA_PATHS[@]} + ${#DATA_VOLUMES[@]})) || die "no DATA_PATHS or DATA_VOLUMES in backup.conf"
  for i in "${!DATA_PATHS[@]}"; do
    p=${DATA_PATHS[i]}
    [[ -e $p ]] || die "data path not found: $p"
    sources+=("$p") keys+=("paths/$i") labels+=("$p")
  done
  for v in "${DATA_VOLUMES[@]}"; do
    p=$(volume_path "$v") || die "Docker volume not found: $v"
    sources+=("$p") keys+=("volumes/$v") labels+=("volume $v")
  done

  data_excludes
  info "Data:"
  for i in "${!sources[@]}"; do
    size=$(size_of "${sources[i]}")
    total=$((total + size))
    echo "    $(human "$size")  ${labels[i]}"
  done
  info "Total: $(human "$total") (limit ${DATA_LIMIT_MB}MB)"

  if ((total >= DATA_LIMIT_MB * 1048576)); then
    echo
    echo "Too large to archive: $(human "$total")."
    echo "Mirror or sync the folders above to an external drive instead."
    echo "Stop the app first so databases are copied cleanly. Nothing was changed."
    exit 3
  fi

  info "Plan: stop the app, copy the data, start it, save $(archive_name data YYYYMMDD_HHMM), keep $KEEP."
  end_if_dry_run
  confirm

  new_work_dir
  : >"$WORK/paths.list"
  for i in "${!DATA_PATHS[@]}"; do printf '%s\t%s\n' "$i" "${DATA_PATHS[i]}" >>"$WORK/paths.list"; done
  mkdir "$WORK/paths" "$WORK/volumes"
  stop_app
  for i in "${!sources[@]}"; do
    info "Copying ${labels[i]}"
    mirror "${sources[i]}" "$WORK/${keys[i]}" "${EXCLUDES[@]}"
  done
  start_app
  pack "$WORK" data
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then data_backup_main "$@"; fi
