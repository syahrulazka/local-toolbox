#!/usr/bin/env bash
# Local Toolbox launcher: start and stop the local server, open it in the browser,
# and add the app to the desktop application menu.
#
#   ./toolbox.sh              start (if needed) and open the browser
#   ./toolbox.sh help         all commands
#
# The server only listens on 127.0.0.1. Port: TOOLBOX_PORT (default 8080).
set -euo pipefail

APP_NAME="Local Toolbox"
ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
PORT="${TOOLBOX_PORT:-8080}"
URL="http://127.0.0.1:${PORT}"
PY="$ROOT/.venv/bin/python"
RUN_DIR="$ROOT/.run"
PID_FILE="$RUN_DIR/server.pid"
LOG_FILE="$RUN_DIR/server.log"
START_TIMEOUT=30
DESKTOP_FILE="${XDG_DATA_HOME:-$HOME/.local/share}/applications/local-toolbox.desktop"

# ------------------------------------------------------------------ output
say() { printf '%s\n' "$*"; }

fail() {
    printf 'Error: %s\n' "$*" >&2
    # Started from the app menu there is no terminal to read, so show a desktop notice too.
    if [[ ! -t 2 ]] && command -v notify-send >/dev/null 2>&1; then
        notify-send --app-name="$APP_NAME" --icon="$ROOT/assets/icon.svg" "$APP_NAME" "$*" || true
    fi
    exit 1
}

# ------------------------------------------------------------------ checks
# Our app answers on the port (identified by its page title).
app_is_up() {
    local page
    if command -v curl >/dev/null 2>&1; then
        page="$(curl -fsS --max-time 2 "$URL/" 2>/dev/null)" || return 1
    else
        page="$("$PY" -c 'import sys, urllib.request as u; print(u.urlopen(sys.argv[1], timeout=2).read().decode())' \
            "$URL/" 2>/dev/null)" || return 1
    fi
    [[ "$page" == *"<title>$APP_NAME</title>"* ]]
}

# Something (anything) accepts connections on the port.
port_in_use() { (exec 3<>"/dev/tcp/127.0.0.1/$PORT") 2>/dev/null; }

# PID of the server this script started, if it is still running.
server_pid() {
    [[ -f "$PID_FILE" ]] || return 1
    local pid
    pid="$(<"$PID_FILE")"
    [[ "$pid" =~ ^[0-9]+$ ]] && kill -0 "$pid" 2>/dev/null \
        && ps -p "$pid" -o args= 2>/dev/null | grep -q "main.py" || { rm -f "$PID_FILE"; return 1; }
    printf '%s\n' "$pid"
}

open_browser() {
    if [[ "${TOOLBOX_NO_BROWSER:-}" == 1 ]]; then
        return
    elif command -v xdg-open >/dev/null 2>&1; then
        xdg-open "$URL" >/dev/null 2>&1 &
    elif command -v open >/dev/null 2>&1; then
        open "$URL"
    else
        say "Open $URL in your browser."
    fi
}

# ------------------------------------------------------------------ commands
cmd_setup() {
    command -v python3 >/dev/null 2>&1 || fail "python3 was not found. Install Python 3.10 or newer."
    python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' \
        || fail "Python 3.10 or newer is needed (found $(python3 --version 2>&1))."
    if [[ ! -x "$PY" ]]; then
        say "Creating the virtual environment in .venv ..."
        python3 -m venv "$ROOT/.venv"
    fi
    say "Installing dependencies (needs internet this one time) ..."
    "$PY" -m pip install --quiet --upgrade pip
    "$PY" -m pip install --quiet -r "$ROOT/requirements.txt"
    say "Done. Start the app with: ./toolbox.sh"
}

cmd_start() {
    if app_is_up; then
        say "$APP_NAME is already running at $URL"
        open_browser
        return
    fi
    [[ -x "$PY" ]] || fail "The app is not installed yet. Run in a terminal: $ROOT/toolbox.sh setup"
    port_in_use && fail "Port $PORT is used by another program. Try: TOOLBOX_PORT=8090 $0"

    mkdir -p "$RUN_DIR"
    cd "$ROOT"
    # Detached from this terminal: closing the window does not stop the server.
    TOOLBOX_PORT="$PORT" PYTHONUNBUFFERED=1 nohup "$PY" main.py >"$LOG_FILE" 2>&1 </dev/null &
    local pid=$!
    printf '%s\n' "$pid" >"$PID_FILE"
    disown "$pid" 2>/dev/null || true

    printf 'Starting %s ' "$APP_NAME"
    local waited=0
    until app_is_up; do
        if ! kill -0 "$pid" 2>/dev/null; then
            printf '\n'
            rm -f "$PID_FILE"
            tail -n 15 "$LOG_FILE" >&2 || true
            fail "the server stopped while starting. Full log: $LOG_FILE"
        fi
        if (( waited >= START_TIMEOUT * 4 )); then
            printf '\n'
            fail "the server did not answer within ${START_TIMEOUT}s. Log: $LOG_FILE"
        fi
        sleep 0.25
        waited=$((waited + 1))
        (( waited % 4 == 0 )) && printf '.'
    done
    printf '\n'
    say "$APP_NAME is running at $URL (stop it with: ./toolbox.sh stop)"
    open_browser
}

cmd_stop() {
    local pid
    if ! pid="$(server_pid)"; then
        if app_is_up; then
            fail "$APP_NAME is running, but it was not started by this script. Stop it where it was started."
        fi
        say "$APP_NAME is not running."
        return
    fi
    kill -TERM "$pid" 2>/dev/null || true
    for _ in $(seq 1 40); do
        kill -0 "$pid" 2>/dev/null || break
        sleep 0.25
    done
    if kill -0 "$pid" 2>/dev/null; then
        kill -KILL "$pid" 2>/dev/null || true
    fi
    rm -f "$PID_FILE"
    say "$APP_NAME stopped."
}

cmd_status() {
    local pid
    if app_is_up; then
        if pid="$(server_pid)"; then
            say "Running at $URL (PID $pid)"
        else
            say "Running at $URL (started outside this script)"
        fi
    else
        say "Not running."
        return 3
    fi
}

cmd_logs() {
    [[ -f "$LOG_FILE" ]] || fail "No log yet. It is created when the app is started with this script."
    tail -n 100 "$LOG_FILE"
}

cmd_install_shortcut() {
    # Spaces are fine inside the quoted Exec path; these characters would need extra escaping.
    [[ "$ROOT" == *[\"\`\$\\%]* ]] \
        && fail "the folder path contains \" \` \$ \\ or %, which a menu entry cannot use. Move the folder."
    mkdir -p "$(dirname "$DESKTOP_FILE")"
    cat >"$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Version=1.5
Name=$APP_NAME
GenericName=File tools
Comment=Offline PDF, image and spreadsheet tools
Exec="$ROOT/toolbox.sh" start
Icon=$ROOT/assets/icon.svg
Terminal=false
Categories=Office;
Keywords=pdf;merge;split;compress;convert;image;resize;excel;csv;word;
StartupNotify=false
Actions=stop;

[Desktop Action stop]
Name=Stop $APP_NAME
Exec="$ROOT/toolbox.sh" stop
EOF
    chmod 644 "$DESKTOP_FILE"
    command -v update-desktop-database >/dev/null 2>&1 \
        && update-desktop-database -q "$(dirname "$DESKTOP_FILE")" 2>/dev/null || true
    say "Added \"$APP_NAME\" to the application menu ($DESKTOP_FILE)."
    say "If you move this folder, run this command again."
}

cmd_uninstall_shortcut() {
    if [[ -f "$DESKTOP_FILE" ]]; then
        rm -f "$DESKTOP_FILE"
        say "Removed \"$APP_NAME\" from the application menu."
    else
        say "There is no menu entry to remove."
    fi
}

cmd_help() {
    cat <<EOF
$APP_NAME launcher

Usage: ./toolbox.sh [command]

  start               Start the app if needed and open it in the browser (default)
  stop                Stop the app
  restart             Stop, then start
  status              Show whether the app is running
  logs                Show the last 100 lines of the server log
  setup               Create .venv and install dependencies (first time only)
  install-shortcut    Add $APP_NAME to the desktop application menu
  uninstall-shortcut  Remove it from the menu
  help                Show this help

Environment: TOOLBOX_PORT (default 8080), TOOLBOX_NO_BROWSER=1 to skip opening the browser.
EOF
}

case "${1:-start}" in
    start) cmd_start ;;
    stop) cmd_stop ;;
    restart) cmd_stop; cmd_start ;;
    status) cmd_status ;;
    logs) cmd_logs ;;
    setup) cmd_setup ;;
    install-shortcut) cmd_install_shortcut ;;
    uninstall-shortcut) cmd_uninstall_shortcut ;;
    help | -h | --help) cmd_help ;;
    *) printf 'Unknown command: %s\n\n' "$1" >&2; cmd_help >&2; exit 2 ;;
esac
