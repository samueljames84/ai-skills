#!/usr/bin/env bash
# fixit: <purpose>
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NAME="$(basename "${BASH_SOURCE[0]}" .sh)"
LOG="$DIR/${NAME}_$(date +%Y%m%d_%H%M).log"
FAILED=0
mask() { sed -E 's/((password|passwd|token|secret|api[_-]?key)["'\'']?[[:space:]]*[=:][[:space:]]*)[^[:space:]]+/\1****/Ig'; }
check() { # check "label" command args...
  local label="$1"; shift
  local out
  if out="$("$@" 2>&1)"; then echo "[OK]   $label"; else echo "[FAIL] $label"; FAILED=1; fi
  [ -n "$out" ] && echo "$out" | sed 's/^/       /'
}
main() {
  echo "===== $NAME $(date '+%F %T') host=$(hostname) ====="
  check "OS" uname -a
  # add checks or actions here
  [ "$FAILED" -eq 0 ] && echo "RESULT: ALL OK" || echo "RESULT: FAILURES FOUND"
}
main 2>&1 | mask | tee -a "$LOG"
echo "Log: $LOG"
