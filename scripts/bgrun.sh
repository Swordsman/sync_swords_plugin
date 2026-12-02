#!/usr/bin/env bash
# bgrun: start a command detached, watch it for up to N seconds, then release the caller.
#
#   bgrun.sh start NAME [--wait SECS] -- CMD [ARGS...]   start, wait up to SECS (default 30), report
#   bgrun.sh wait  NAME                                  block until NAME exits; print its tail (use this as a
#                                                        background tool call, so its exit is the notification)
#   bgrun.sh status [NAME]                               one line per job: running / exit code, log size
#
# Jobs live in $BGRUN_DIR (default: ${TMPDIR:-/tmp}/bgrun). Per job: NAME.log (stdout+stderr), NAME.pid,
# NAME.exit (written only when the command ends), NAME.cmd. Output is never lost to a closed pipe, and the
# caller is never stuck behind a long job with no visibility.
set -u
DIR="${BGRUN_DIR:-${TMPDIR:-/tmp}/bgrun}"
mkdir -p "$DIR"
TAIL="${BGRUN_TAIL:-15}"

report() {  # NAME
  local n="$1"
  if [ -f "$DIR/$n.exit" ]; then
    echo "[$n] exited $(cat "$DIR/$n.exit") after $(( $(stat -c %Y "$DIR/$n.exit") - $(stat -c %Y "$DIR/$n.cmd") ))s; log $DIR/$n.log ($(wc -l < "$DIR/$n.log") lines), tail:"
    tail -n "$TAIL" "$DIR/$n.log"
  else
    echo "[$n] still running (pid $(cat "$DIR/$n.pid" 2>/dev/null)); log $DIR/$n.log ($( (wc -l < "$DIR/$n.log") 2>/dev/null || echo 0) lines), last lines:"
    tail -n 5 "$DIR/$n.log" 2>/dev/null
    echo "[$n] to be notified on exit: run '$0 wait $n' as a background call"
  fi
}

case "${1:-}" in
  start)
    n="${2:?name}"; shift 2; wait_s=30
    if [ "${1:-}" = "--wait" ]; then wait_s="$2"; shift 2; fi
    [ "${1:-}" = "--" ] && shift
    [ $# -gt 0 ] || { echo "bgrun: no command" >&2; exit 2; }
    if [ -f "$DIR/$n.pid" ] && [ ! -f "$DIR/$n.exit" ] && kill -0 "$(cat "$DIR/$n.pid")" 2>/dev/null; then
      echo "bgrun: job $n is already running" >&2; exit 2
    fi
    rm -f "$DIR/$n.exit" "$DIR/$n.log"
    printf '%q ' "$@" > "$DIR/$n.cmd"; echo >> "$DIR/$n.cmd"
    # setsid + nohup: survives the caller's shell; the exit code is written by the wrapper shell itself.
    setsid nohup bash -c '"$@" > "$0.log" 2>&1 < /dev/null; echo $? > "$0.exit"' "$DIR/$n" "$@" > /dev/null 2>&1 &
    echo $! > "$DIR/$n.pid"
    for ((i = 0; i < wait_s; i++)); do [ -f "$DIR/$n.exit" ] && break; sleep 1; done
    report "$n"
    ;;
  wait)
    n="${2:?name}"
    [ -f "$DIR/$n.cmd" ] || { echo "bgrun: no job $n" >&2; exit 2; }
    while [ ! -f "$DIR/$n.exit" ]; do
      if ! kill -0 "$(cat "$DIR/$n.pid" 2>/dev/null)" 2>/dev/null && [ ! -f "$DIR/$n.exit" ]; then
        sleep 2; [ -f "$DIR/$n.exit" ] || { echo "[$n] process gone without an exit file (killed?)"; tail -n "$TAIL" "$DIR/$n.log"; exit 1; }
      fi
      sleep 3
    done
    report "$n"
    ;;
  status)
    for c in "$DIR"/${2:-*}.cmd; do
      [ -f "$c" ] || continue; n=$(basename "$c" .cmd)
      if [ -f "$DIR/$n.exit" ]; then s="exit $(cat "$DIR/$n.exit")"
      elif kill -0 "$(cat "$DIR/$n.pid" 2>/dev/null)" 2>/dev/null; then s="running"
      else s="gone (killed, no exit code)"; fi
      echo "$n: $s, $( (wc -l < "$DIR/$n.log") 2>/dev/null || echo 0) log lines"
    done
    ;;
  *) sed -n '2,10p' "$0"; exit 2 ;;
esac
