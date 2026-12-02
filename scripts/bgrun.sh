#!/usr/bin/env bash
# bgrun: start a command detached, watch it for up to N seconds, then release the caller.
#
#   bgrun.sh start NAME [--wait SECS] -- CMD [ARGS...]   start, wait up to SECS (default 30), report
#   bgrun.sh wait  NAME                                  block until NAME exits; print its tail (use this as a
#                                                        background tool call, so its exit is the notification)
#   bgrun.sh status [NAME]                               one line per job: running / paused / exit code, log size
#   bgrun.sh progress NAME [SECS] [PATTERN]              every SECS (default 60) print ONE summary line (new log
#                                                        lines, last line, error count); exits when the job ends.
#                                                        Run it under a Monitor tool so each line is a notification.
#   bgrun.sh pause NAME | cont NAME                      freeze / thaw the whole job (SIGSTOP / SIGCONT): the
#                                                        emergency brake that keeps all in-memory state
#   bgrun.sh stop NAME                                   end the job (SIGTERM to its process group); exit file says
#                                                        "stopped", so wait/status report it honestly
#   bgrun.sh resume NAME                                 run the same command again. Pairs with jobs that checkpoint:
#                                                        append each finished item to their output file and skip
#                                                        finished items on start, so a resume loses only in-flight work
#
# Jobs live in $BGRUN_DIR (default: ${TMPDIR:-/tmp}/bgrun). Per job: NAME.log (stdout+stderr), NAME.pid,
# NAME.exit (written only when the command ends), NAME.cmd. Output is never lost to a closed pipe, and the
# caller is never stuck behind a long job with no visibility.
set -u
# The whole script is one function, called on the last line: bash parses all of it before running any of it,
# so rewriting this file while a copy runs (a long `wait`) cannot make the running copy execute fragments.
main() {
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
    echo "[$n] to be notified on exit: run '$SELF wait $n' as a background call"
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
  progress)
    n="${2:?name}"; every="${3:-60}"; pat="${4:-error|Error|Traceback|Killed}"; seen=0
    [ -f "$DIR/$n.cmd" ] || { echo "bgrun: no job $n" >&2; exit 2; }
    while :; do
      done_now=0; [ -f "$DIR/$n.exit" ] && done_now=1
      total=$( (wc -l < "$DIR/$n.log") 2>/dev/null || echo 0)
      errs=$(grep -cE "$pat" "$DIR/$n.log" 2>/dev/null || true)
      if [ "$total" != "$seen" ] || [ $done_now = 1 ]; then
        state=running; [ $done_now = 1 ] && state="exited $(cat "$DIR/$n.exit")"
        [ "$(awk '{print $3}' "/proc/$(cat "$DIR/$n.pid" 2>/dev/null)/stat" 2>/dev/null)" = T ] && state=paused
        echo "[$n] $state: +$((total - seen)) lines ($total total), errors $errs, last: $(tail -n 1 "$DIR/$n.log" 2>/dev/null | cut -c1-160)"
        seen=$total
      fi
      [ $done_now = 1 ] && exit 0
      if ! kill -0 "$(cat "$DIR/$n.pid" 2>/dev/null)" 2>/dev/null; then sleep 2; [ -f "$DIR/$n.exit" ] || { echo "[$n] gone (killed, no exit code)"; exit 1; }; fi
      sleep "$every"
    done
    ;;
  pause|cont)
    n="${2:?name}"; sig=STOP; [ "$1" = cont ] && sig=CONT
    w=paused; [ "$1" = cont ] && w=continued
    kill -s $sig -- "-$(cat "$DIR/$n.pid")" && echo "[$n] $w (process group $(cat "$DIR/$n.pid"))"
    ;;
  stop)
    n="${2:?name}"; pid=$(cat "$DIR/$n.pid")
    kill -s CONT -- "-$pid" 2>/dev/null; kill -s TERM -- "-$pid" 2>/dev/null
    for i in 1 2 3 4 5; do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
    kill -0 "$pid" 2>/dev/null && kill -s KILL -- "-$pid" 2>/dev/null
    echo stopped > "$DIR/$n.exit"; echo "[$n] stopped; log kept at $DIR/$n.log"
    ;;
  resume)
    n="${2:?name}"; [ -f "$DIR/$n.cmd" ] || { echo "bgrun: no job $n" >&2; exit 2; }
    eval "set -- $(cat "$DIR/$n.cmd")"; cp "$DIR/$n.log" "$DIR/$n.log.$(date -u +%Y%m%dT%H%M%SZ)" 2>/dev/null
    exec "$SELF" start "$n" -- "$@"
    ;;
  status)
    for c in "$DIR"/${2:-*}.cmd; do
      [ -f "$c" ] || continue; n=$(basename "$c" .cmd)
      if [ -f "$DIR/$n.exit" ]; then s="exit $(cat "$DIR/$n.exit")"
      elif grep -q '^T$' <(awk '{print $3}' "/proc/$(cat "$DIR/$n.pid" 2>/dev/null)/stat" 2>/dev/null); then s="paused"
      elif kill -0 "$(cat "$DIR/$n.pid" 2>/dev/null)" 2>/dev/null; then s="running"
      else s="gone (killed, no exit code)"; fi
      echo "$n: $s, $( (wc -l < "$DIR/$n.log") 2>/dev/null || echo 0) log lines"
    done
    ;;
  *) sed -n '2,23p' "$0"; exit 2 ;;
esac
}
SELF="$0"; main "$@"; exit $?  # one line: the exit is parsed before main runs
