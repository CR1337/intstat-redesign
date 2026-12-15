# Shared by the scripts in bin/. Not a command: sourced, not run.
set -euo pipefail

# every script works from the repository root, wherever it is called from
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

CONTAINER="mysql-test-container"
UI_PORT="${INTSTAT_UI_PORT:-8000}"
UI_URL="http://127.0.0.1:${UI_PORT}/"
UI_PID_FILE="logs/ui.pid"
UI_LOG="logs/ui.log"
# what bin/make generates and bin/remove deletes again
GENERATED_FILES=(container/init.sql ui/models.py doc/documentation.md docker-compose.yml)

usage() {
    # the comment block at the top of the calling script
    sed -n '2,/^[^#]/{/^#/s/^# \{0,1\}//p}' "$0"
}
for arg in "$@"; do
    if [[ "$arg" == "-h" || "$arg" == "--help" ]]; then
        usage
        exit 0
    fi
done

info() { echo "==> $*"; }
fail() { echo "Error: $*" >&2; exit 1; }

confirm() {
    # confirm "question" "$@": yes without asking when the arguments contain -y or --yes
    local question="$1"; shift
    for arg in "$@"; do
        [[ "$arg" == "-y" || "$arg" == "--yes" ]] && return 0
    done
    read -r -p "$question [y/N] " answer
    [[ "$answer" == "y" || "$answer" == "Y" ]] || { echo "Aborted."; exit 1; }
}

use_venv() {
    # the Python environment of the project, if there is one
    if [[ -f .venv/bin/activate ]]; then
        # shellcheck disable=SC1091
        source .venv/bin/activate
    fi
}

root_password() {
    [[ -f .env ]] || fail ".env is missing; it needs the line MYSQL_ROOT_PASSWORD=…"
    grep '^MYSQL_ROOT_PASSWORD=' .env | cut -d= -f2-
}

container_exists() { [[ -n "$(docker ps -aq --filter "name=^${CONTAINER}$")" ]]; }
container_running() { [[ -n "$(docker ps -q --filter "name=^${CONTAINER}$")" ]]; }

wait_for_database() {
    # over TCP, which MySQL only opens once init.sql has run (it initialises with networking switched off)
    local password
    password="$(root_password)"
    info "Waiting for the database …"
    for _ in $(seq 1 180); do
        if docker exec "$CONTAINER" mysqladmin ping -h 127.0.0.1 -uroot -p"$password" --silent > /dev/null 2>&1; then
            return 0
        fi
        sleep 2
    done
    fail "the database did not start within 6 minutes; see: docker logs $CONTAINER"
}

ui_pid() {
    # the process group of the running UI, empty if it does not run
    [[ -f "$UI_PID_FILE" ]] || return 0
    local pid
    pid="$(cat "$UI_PID_FILE")"
    if kill -0 "$pid" 2> /dev/null; then
        echo "$pid"
    else
        rm -f "$UI_PID_FILE"
    fi
}

stop_ui() {
    local pid
    pid="$(ui_pid)"
    [[ -n "$pid" ]] || return 0
    info "Stopping the UI …"
    # the UI runs in its own process group (setsid), so its child processes stop with it
    kill -TERM -- "-$pid" 2> /dev/null || true
    for _ in $(seq 1 20); do
        kill -0 "$pid" 2> /dev/null || break
        sleep 0.5
    done
    kill -KILL -- "-$pid" 2> /dev/null || true
    rm -f "$UI_PID_FILE"
}

stop_database() {
    if container_running; then
        info "Stopping the database …"
        docker stop "$CONTAINER" > /dev/null
    fi
}

has_test_data() {
    # dummy_data.py marks its data set with Germany (MARKER_ISO3)
    local password
    password="$(root_password)"
    [[ "$(docker exec "$CONTAINER" mysql -uroot -p"$password" --batch --skip-column-names \
        -e "SELECT COUNT(*) FROM intstat2.view_laender_aktuell WHERE iso3 = 'DEU';" 2> /dev/null)" == "1" ]]
}
