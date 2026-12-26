#!/usr/bin/env bash
# discover.sh - read-only survey of a Docker app or systemd service.
# Changes nothing. Environment values are masked unless the key is clearly harmless.

usage() {
  cat <<'EOF'
Usage: discover.sh [options] <app>
       discover.sh --list

Read-only survey of how an app is set up: Compose files, containers, ports,
mounted folders and volumes, sizes and systemd unit. Paste the output to your AI.

  <app>              Compose project, container or systemd service name
  -l, --list         List the apps that can be surveyed
  --no-size          Skip size calculation (faster for huge folders)
  --limit MB         Data size limit (default 50)
  --apps-dir DIR     Parent of app folders (default $HOME)
  --appdata-dir DIR  Parent of app data folders (default $HOME/appdata)
  --backups-dir DIR  Parent of backup folders (default $HOME/backups)
  -h, --help         Show this help

Uses 'sudo -n' when needed to read sizes; never prompts for a password.
EOF
}

die() { echo "discover.sh: $*" >&2; exit 2; }
section() { printf '\n## %s\n' "$1"; }
dk() { "${DOCKER[@]}" "$@"; }
as_root() { if sudo -n true 2>/dev/null; then sudo -n "$@"; else "$@"; fi; }

detect_docker() {
  HAS_DOCKER=1 DOCKER=(docker)
  docker info >/dev/null 2>&1 && return
  if sudo -n docker info >/dev/null 2>&1; then DOCKER=(sudo -n docker); else HAS_DOCKER=0; fi
}

bytes_of() {
  ((SIZES)) || return 1
  local out
  out=$(as_root du -sb -- "$1" 2>/dev/null) || return 1
  echo "${out%%[[:space:]]*}"
}

human() { numfmt --to=iec --suffix=B "$1" 2>/dev/null || echo "${1}B"; }

size_label() {
  local b
  ((SIZES)) || { echo "not measured"; return; }
  as_root test -e "$1" || { echo "missing"; return; }
  if b=$(bytes_of "$1"); then human "$b"; else echo "unreadable"; fi
}

# stdin: KEY=VALUE, one per line
mask_env() {
  local line key val
  while IFS= read -r line; do
    key=${line%%=*} val=${line#*=}
    if [[ -z $val || $val == '""' || $val == "''" ]]; then
      val='(empty)'
    elif [[ ${key^^} =~ (PASS|SECRET|TOKEN|KEY$|CRED|SALT) || $val == *://*@* ]]; then
      val='***'
    elif ! [[ ${key^^} =~ (^|_)(TZ|PUID|PGID|UID|GID|UMASK)$|PORT$|_(DIR|PATH|LOCATION|VERSION)$ ]]; then
      val='***'
    fi
    echo "  $key=$val"
  done
}

# Lines inside a multi-line quoted value are skipped so no part of a secret is printed.
env_file_pairs() {
  local line val quote=
  while IFS= read -r line || [[ -n $line ]]; do
    line=${line%$'\r'}
    if [[ -n $quote ]]; then
      [[ $line == *"$quote"* ]] && quote=
      continue
    fi
    [[ $line =~ ^[[:space:]]*(export[[:space:]]+)?([A-Za-z_][A-Za-z0-9_.]*)=(.*)$ ]] || continue
    val=${BASH_REMATCH[3]}
    echo "${BASH_REMATCH[2]}=$val"
    case $val in
      \"*) [[ ${val:1} == *\"* ]] || quote='"' ;;
      \'*) [[ ${val:1} == *\'* ]] || quote="'" ;;
    esac
  done
}

ports_of() {
  dk inspect -f '{{range $p, $b := .HostConfig.PortBindings}}{{range $b}}{{.HostIp}}|{{.HostPort}}|{{$p}}{{println}}{{end}}{{end}}' "$1" |
    awk -F'|' 'NF==3 { split($3, c, "/"); print $1 "|" c[2] "|" $2 "|" c[1] }' |
    sort -t'|' -k1,1 -k2,2 -k3,3n |
    awk -F'|' '
      function flush() {
        if (key == "") return
        h = (h1 == h2) ? h1 : h1 "-" h2; c = (c1 == c2) ? c1 : c1 "-" c2
        printf "%s%s->%s/%s  ", (ip == "" ? "" : ip ":"), h, c, proto
      }
      {
        if (key == $1 "|" $2 && $3 == h2 + 1 && $4 == c2 + 1) { h2 = $3; c2 = $4; next }
        flush(); key = $1 "|" $2; ip = $1; proto = $2; h1 = h2 = $3; c1 = c2 = $4
      }
      END { flush() }'
}

list_apps() {
  if ((HAS_DOCKER)); then
    section "Compose projects"
    dk compose ls -a
    section "Containers outside Compose (docker run, Portainer)"
    dk ps -a --format '{{.Label "com.docker.compose.project"}}|{{.Names}} | {{.Image}} | {{.Status}}' |
      sed -n 's/^|/  /p'
  else
    echo "Docker is not available to this user."
  fi
  section "Local systemd services"
  find /etc/systemd/system -maxdepth 1 -type f -name '*.service' -printf '  %f\n' 2>/dev/null | sort
}

# Sets TYPE, PROJECT, APP_DIR, CIDS, FILES
find_app() {
  TYPE="" PROJECT="" APP_DIR="" CIDS=() FILES=()
  if ((HAS_DOCKER)); then
    mapfile -t CIDS < <(dk ps -aq --filter "label=com.docker.compose.project=$APP")
    if ((${#CIDS[@]})); then
      TYPE=compose PROJECT=$APP
    elif dk container inspect "$APP" >/dev/null 2>&1; then
      PROJECT=$(dk inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' "$APP")
      if [[ -n $PROJECT ]]; then
        TYPE=compose
        mapfile -t CIDS < <(dk ps -aq --filter "label=com.docker.compose.project=$PROJECT")
      else
        TYPE=container CIDS=("$APP")
      fi
    fi
  fi

  local f
  if [[ $TYPE == compose ]]; then
    APP_DIR=$(dk inspect -f '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' "${CIDS[0]}")
    f=$(dk inspect -f '{{index .Config.Labels "com.docker.compose.project.config_files"}}' "${CIDS[0]}")
    IFS=, read -ra FILES <<<"$f"
  fi
  [[ -n $APP_DIR ]] || { [[ -d $APPS_DIR/$APP ]] && APP_DIR=$APPS_DIR/$APP; }
  if ((${#FILES[@]} == 0)) && [[ -n $APP_DIR ]]; then
    for f in "$APP_DIR"/{compose,docker-compose}.{yml,yaml}; do
      [[ -f $f ]] && FILES+=("$f")
    done
    if ((${#FILES[@]})) && [[ -z $TYPE ]]; then TYPE=compose PROJECT=$APP; fi
  fi
}

show_compose() {
  section "Compose files"
  local f args=()
  for f in "${FILES[@]}"; do
    if [[ -r $f ]]; then
      echo "$f"
      args+=(-f "$f")
      grep -nE '^[[:space:]]*(build|context|dockerfile|env_file|network_mode|container_name|privileged|external)[[:space:]]*:' "$f" |
        sed -E 's#://[^/@ ]*@#://***@#g; s/^/  line /'
    else
      echo "$f (not readable from the host; possibly a Portainer stack)"
    fi
  done
  if ((${#CIDS[@]} == 0 && ${#args[@]} && HAS_DOCKER)); then
    echo "No containers exist yet. Mounts declared in Compose:"
    dk compose "${args[@]}" config 2>/dev/null | grep -E '^[[:space:]]+(- type|source|target):'
  fi
}

show_env_files() {
  local f found=0
  for f in "$APP_DIR"/.env "$APP_DIR"/*.env "$APP_DIR"/.env.*; do
    [[ -f $f ]] || continue
    ((found++)) || section "Env files (values masked)"
    echo "$f"
    as_root cat -- "$f" | env_file_pairs | mask_env
  done
}

show_containers() {
  ((${#CIDS[@]})) || return 0
  section "Containers"
  local c image added
  for c in "${CIDS[@]}"; do
    dk inspect -f '{{.Name}} | {{.Config.Image}} | {{.State.Status}} | restart={{.HostConfig.RestartPolicy.Name}} | network={{.HostConfig.NetworkMode}}' "$c" | sed 's#^/##'
    echo "  ports: $(ports_of "$c")"
    echo "  networks: $(dk inspect -f '{{range $n, $_ := .NetworkSettings.Networks}}{{$n}} {{end}}' "$c")"
    image=$(dk inspect -f '{{.Image}}' "$c")
    # A rebuild can remove the old image ID, so fall back to the image name.
    dk image inspect "$image" >/dev/null 2>&1 || image=$(dk inspect -f '{{.Config.Image}}' "$c")
    added=$(
      grep -vxFf <(dk image inspect -f '{{range .Config.Env}}{{printf "%q" .}}{{println}}{{end}}' "$image" 2>/dev/null | sed '/^$/d') \
        <(dk inspect -f '{{range .Config.Env}}{{printf "%q" .}}{{println}}{{end}}' "$c" | sed '/^$/d') |
        sed 's/^"//; s/"$//' | mask_env | sed 's/^/  /'
    )
    [[ -n $added ]] && printf '  settings added to the image defaults (values masked):\n%s\n' "$added"
  done
}

never_archive() {
  case $1 in
    / | /run | /run/* | /var/run | /var/run/* | /proc* | /sys* | /dev | /dev/* | /tmp | /tmp/*) return 0 ;;
    /boot* | /var/lib/docker | /var/lib/docker/* | /etc/localtime | /etc/timezone) return 0 ;;
  esac
  return 1
}

overlaps() { [[ $1 == "$2" || $1 == "$2"/* || $2 == "$1"/* ]]; }

# A media library by its folder name, on the host or inside the container
is_media() {
  local name=${1##*/}
  [[ ${name,,} =~ ^(media|music|movies|films|tv|series|videos?|photos?|pictures)$ ]]
}

# Sets SUM and UNKNOWN. A path inside another listed path is counted once.
sum_paths() {
  SUM=0 UNKNOWN=0
  local p r b roots=()
  while IFS= read -r p; do
    [[ -n $p ]] || continue
    for r in "${roots[@]}"; do
      [[ $p == "$r" || $p == "$r"/* ]] && continue 2
    done
    roots+=("$p")
    if b=$(bytes_of "$p"); then SUM=$((SUM + b)); else UNKNOWN=1; fi
  done < <(printf '%s\n' "$@" | LC_ALL=C sort)
}

show_mounts() {
  ((${#CIDS[@]})) || return 0
  local fmt ids all names row other cname type vol src dest rw kind users key note
  fmt='{{$n := .Name}}{{$p := index .Config.Labels "com.docker.compose.project"}}{{range .Mounts}}{{$n}}|{{$p}}|{{.Type}}|{{.Name}}|{{.Source}}|{{.Destination}}|{{.RW}}{{println}}{{end}}'
  mapfile -t ids < <(dk ps -aq)
  mapfile -t all < <(dk inspect -f "$fmt" "${ids[@]}" | sed '/^$/d')
  names=" $(dk inspect -f '{{.Name}}' "${CIDS[@]}" | tr '\n' ' ')"

  local -A seen=()
  local counted=() shared=() media=() mine=${PROJECT:-$APP}
  section "Mounts"
  for row in "${all[@]}"; do
    IFS='|' read -r cname _ type vol src dest rw <<<"$row"
    [[ $names == *" $cname "* ]] || continue
    [[ $type == tmpfs ]] && continue
    key=$type:$src
    [[ -n ${seen[$key]:-} ]] && continue
    seen[$key]=1

    if [[ $type == volume ]]; then
      kind="volume $vol"
      [[ $vol =~ ^[0-9a-f]{64}$ ]] && kind="anonymous volume ${vol:0:12}"
    elif never_archive "$src"; then
      printf '%s -> %s\n  NEVER ARCHIVE (system path or socket)\n' "$src" "$dest"
      continue
    else
      case $src in
        "$APP_DIR" | "$APP_DIR"/*) kind="folder inside the app folder" ;;
        "$APPDATA_DIR/$APP" | "$APPDATA_DIR/$APP"/*) kind="appdata folder" ;;
        /etc/* | /var/log/* | /usr/*) kind="host system path" ;;
        *) kind="folder outside the app folder" ;;
      esac
    fi

    users=$(
      for other in "${all[@]}"; do
        IFS='|' read -r c2 p2 t2 v2 s2 _ <<<"$other"
        o=${p2:-${c2#/}}
        [[ $o == "$mine" || $t2 != "$type" ]] && continue
        if [[ $type == volume ]]; then
          [[ $v2 == "$vol" ]] && echo "$o"
        elif ! never_archive "$s2" && overlaps "$src" "$s2"; then
          echo "$o"
        fi
      done | sort -u | tr '\n' ' '
    )

    note=
    [[ -n $users ]] && note+=" | SHARED with: ${users% }"
    [[ $dest =~ (cache|log|transcode) ]] && note+=" | looks like cache or logs"
    [[ $rw == false ]] && note+=" | read-only"
    local library=0
    if is_media "$src" || is_media "$dest"; then
      library=1
      note+=" | MEDIA LIBRARY: leave out"
    fi
    printf '%s -> %s\n  %s | size %s%s\n' "$src" "$dest" "$kind" "$(size_label "$src")" "$note"
    if [[ $kind != "host system path" ]]; then
      if ((library)); then media+=("$src")
      elif [[ -n $users ]]; then shared+=("$src")
      else counted+=("$src")
      fi
    fi
  done

  section "Data size"
  ((SIZES)) || { echo "not measured (--no-size)"; return; }
  sum_paths "${counted[@]}"
  local total=$SUM unknown=$UNKNOWN
  echo "Total: $(human "$total") (this app's own paths; excludes media, shared, host system and never-archive)"
  if ((${#media[@]})); then
    sum_paths "${media[@]}"
    echo "Media libraries, not in the total: $(human "$SUM") (never backed up)"
  fi
  if ((${#shared[@]})); then
    sum_paths "${shared[@]}"
    echo "Shared with other apps, not in the total: $(human "$SUM") (ask before including)"
  fi
  ((unknown)) && echo "WARNING: some paths could not be measured; the real total is higher."
  if ((total >= LIMIT_MB * 1048576)); then
    echo "Limit ${LIMIT_MB}MB: AT OR OVER. Do not archive; mirror or sync to an external drive."
  elif ((unknown)); then
    echo "Limit ${LIMIT_MB}MB: UNKNOWN"
  else
    echo "Limit ${LIMIT_MB}MB: UNDER. Safe to archive."
  fi
}

show_app_folder() {
  [[ -n $APP_DIR && -d $APP_DIR ]] || return 0
  section "App folder contents: $APP_DIR"
  local f
  for f in "$APP_DIR"/* "$APP_DIR"/.[!.]*; do
    [[ -e $f ]] || continue
    printf '  %s%s  %s\n' "${f##*/}" "$([[ -d $f ]] && echo /)" "$(size_label "$f")"
  done
}

show_systemd() {
  local unit=$APP.service p dir
  [[ $(systemctl show -p LoadState --value "$unit" 2>/dev/null) == loaded ]] || return 1
  prop() { systemctl show -p "$1" --value "$unit"; }
  section "systemd service: $unit"
  echo "unit file: $(prop FragmentPath)"
  p=$(prop DropInPaths)
  [[ -n $p ]] && echo "overrides: $p"
  echo "state: $(prop ActiveState), $(systemctl is-enabled "$unit" 2>/dev/null)"
  p=$(prop User)
  echo "user: ${p:-root}"
  dir=$(prop WorkingDirectory)
  dir=${dir#!}
  echo "working directory: ${dir:-none}${dir:+ (size $(size_label "$dir"))}"
  p=$(prop ExecStart)
  echo "program: $(sed -nE 's/.*path=([^ ;]+).*/\1/p' <<<"$p")"
  p=$(sed -nE 's/.*argv\[\]=[^ ]+ (\/[^ ;=]+).*/\1/p' <<<"$p")
  [[ -n $p ]] && echo "first path argument: $p"
  p=$(prop EnvironmentFiles)
  [[ -n $p ]] && echo "environment files: $p"
  p=$(prop Environment)
  if [[ -n $p ]]; then
    echo "environment (values masked):"
    xargs -n1 printf '%s\n' <<<"$p" 2>/dev/null | mask_env
  fi
  echo "Other arguments are hidden; read the unit file yourself if data paths are passed there."
}

survey() {
  find_app
  local has_unit=0
  [[ $(systemctl show -p LoadState --value "$APP.service" 2>/dev/null) == loaded ]] && has_unit=1
  if [[ -z $TYPE ]] && ((!has_unit)); then
    echo "No Compose project, container or service named '$APP'. Try --list." >&2
    exit 1
  fi

  echo "# discover: $APP"
  section "Summary"
  case $TYPE in
    compose) echo "type: Docker Compose (project $PROJECT)" ;;
    container) echo "type: standalone container (docker run or Portainer)" ;;
  esac
  ((has_unit)) && echo "type: systemd service"
  [[ -n $TYPE ]] && ((has_unit)) && echo "NOTE: both a container and a service use this name; ask which to back up."
  echo "host: $(. /etc/os-release 2>/dev/null; echo "${PRETTY_NAME:-unknown}") $(uname -m), user $(id -un)"
  echo "app folder: ${APP_DIR:-none found}"
  local d
  for d in "$APPDATA_DIR/$APP" "$BACKUPS_DIR/$APP"; do
    echo "$d: $([[ -d $d ]] && echo exists || echo "not there")"
  done

  if [[ $TYPE == compose ]]; then show_compose; fi
  [[ -n $APP_DIR ]] && show_env_files
  show_containers
  show_mounts
  show_app_folder
  show_systemd
  return 0
}

main() {
  APPS_DIR=$HOME APPDATA_DIR=$HOME/appdata BACKUPS_DIR=$HOME/backups
  LIMIT_MB=50 SIZES=1 APP=
  local list=0
  while (($#)); do
    case $1 in
      -h | --help) usage; return 0 ;;
      -l | --list) list=1 ;;
      --no-size) SIZES=0 ;;
      --limit | --apps-dir | --appdata-dir | --backups-dir)
        (($# > 1)) || die "$1 needs a value"
        case $1 in
          --limit) LIMIT_MB=$2 ;;
          --apps-dir) APPS_DIR=${2%/} ;;
          --appdata-dir) APPDATA_DIR=${2%/} ;;
          --backups-dir) BACKUPS_DIR=${2%/} ;;
        esac
        shift
        ;;
      -*) die "unknown option: $1" ;;
      *) [[ -z $APP ]] || die "give one app at a time"; APP=$1 ;;
    esac
    shift
  done
  [[ $LIMIT_MB =~ ^[0-9]+$ ]] || die "--limit needs a whole number"
  detect_docker
  if ((list)); then list_apps; return 0; fi
  [[ -n $APP ]] || { usage >&2; return 2; }
  [[ $APP =~ ^[A-Za-z0-9][A-Za-z0-9._@-]*$ ]] || die "invalid app name: $APP"
  survey
}

main "$@"; exit
