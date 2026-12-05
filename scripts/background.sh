#!/usr/bin/env sh
# Run MCP Test Server in the background, supervised by tmux (Linux / WSL).
#
#   scripts/background.sh start [PORT]    start on 127.0.0.1:PORT (default 8711)
#   scripts/background.sh status [PORT]   process, uptime, listener, /healthz
#   scripts/background.sh stop [PORT]     stop it
#   scripts/background.sh log [PORT]      follow its log
#
# It uses a tmux server of its own (socket "mcp-test-server"), so it never touches other tmux
# sessions. PID and log live outside the repository, in ${XDG_STATE_HOME:-~/.local/state}/mcp-test-server.
# The process survives the terminal that started it, not a reboot or `wsl --shutdown`.
set -eu
cd "$(dirname "$0")/.."

cmd="${1:-status}"
port="${2:-${MCP_TEST_SERVER_PORT:-8711}}"
socket="mcp-test-server"
session="mcp-test-server-$port"
state="${XDG_STATE_HOME:-$HOME/.local/state}/mcp-test-server"
pidfile="$state/server-$port.pid"
logfile="$state/server-$port.log"

command -v tmux >/dev/null 2>&1 || { echo "tmux is required (sudo apt install tmux)" >&2; exit 2; }

running() { tmux -L "$socket" has-session -t "$session" 2>/dev/null; }
listening() { ss -ltn "sport = :$port" 2>/dev/null | grep -q LISTEN; }
# True when the listener on $port belongs to the PID in $pidfile (not to another program).
ours() { [ -s "$pidfile" ] && ss -ltnp "sport = :$port" 2>/dev/null | grep -q "pid=$(cat "$pidfile")[,)]"; }

case "$cmd" in
  start)
    if running; then
      echo "already running: tmux session $session (pid $(cat "$pidfile" 2>/dev/null || echo '?'))"
      exit 0
    fi
    if listening; then
      echo "127.0.0.1:$port is already in use by another program; not starting a duplicate." >&2
      echo "Check it with: scripts/run.sh smoke --port $port, or pick another port." >&2
      exit 2
    fi
    mkdir -p "$state" && chmod 700 "$state"
    if [ ! -x .venv/bin/mcp-test-server ]; then
      ./scripts/run.sh --version >/dev/null   # creates .venv on first run
    fi
    rm -f "$pidfile"
    # exec keeps one PID from the shell to the server, so the PID file names the server itself.
    tmux -L "$socket" new-session -d -s "$session" -c "$PWD" \
      "sh -c 'echo \$\$ > \"$pidfile\"; exec .venv/bin/mcp-test-server serve --port $port >> \"$logfile\" 2>&1'"
    i=0
    while [ $i -lt 40 ]; do
      if ours && curl -fs --max-time 1 "http://127.0.0.1:$port/healthz" >/dev/null 2>&1; then
        echo "started: http://127.0.0.1:$port/mcp (tmux session $session, pid $(cat "$pidfile"))"
        echo "log: $logfile"
        exit 0
      fi
      if ! running; then
        echo "failed to start; last log lines:" >&2
        tail -5 "$logfile" >&2 || true
        exit 1
      fi
      i=$((i + 1)); sleep 0.25
    done
    echo "started but its own listener did not answer within 10 s; see $logfile" >&2
    exit 1
    ;;
  status)
    if ! running; then echo "not running (no tmux session $session)"; exit 3; fi
    pid="$(cat "$pidfile" 2>/dev/null || echo '')"
    echo "tmux session: $session (socket $socket)"
    [ -n "$pid" ] && ps -o pid=,etime=,args= -p "$pid" | sed 's/^ */pid /' || echo "pid unknown"
    ss -ltn "sport = :$port" 2>/dev/null | tail -n +2 | sed 's/^/listener: /' || true
    ours && echo "listener owner: this pid" || echo "listener owner: NOT this pid (check it)"
    printf 'healthz: '; curl -s --max-time 3 "http://127.0.0.1:$port/healthz" || echo "no answer"
    echo
    echo "MCP check: scripts/run.sh smoke --port $port"
    ;;
  stop)
    if ! running; then echo "not running"; exit 0; fi
    pid="$(cat "$pidfile" 2>/dev/null || echo '')"
    [ -n "$pid" ] && kill "$pid" 2>/dev/null || true
    i=0; while running && [ $i -lt 20 ]; do i=$((i + 1)); sleep 0.25; done
    running && tmux -L "$socket" kill-session -t "$session"
    rm -f "$pidfile"
    echo "stopped"
    ;;
  log)
    exec tail -f "$logfile"
    ;;
  *)
    echo "usage: $0 start|status|stop|log [PORT]" >&2; exit 2
    ;;
esac
