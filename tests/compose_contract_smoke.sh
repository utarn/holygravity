#!/usr/bin/env bash
# ==============================================================================
# HolyGravity — Compose contract smoke check
#
# Verifies the two Compose surfaces without touching the normal `holygravity`
# project:
#   - `docker compose -f <file> config -q` validates for both files
#   - quick/full parity: terminal port mapping, the three bind mounts, the
#     active environment, restart, shm_size, network mode, extra_hosts
#   - every published port is loopback-only; no host networking, SYS_ADMIN,
#     SYS_PTRACE, seccomp=unconfined, cap_add, security_opt, or privileged
#   - both files carry the complete commented dev-app port template
#     (3000, 5173, 4321, 4173, 8000, HOLYGRAVITY_WEB_PORT)
#   - the full file's annotations/override variables are present and no secret
#     is committed
#   - real reachability: the 8000 mapping is uncommented in a temporary copy of
#     docker-compose.full.yaml, a separate Compose project starts, a dev server
#     runs inside the container, and the host fetches a sentinel file over
#     http://127.0.0.1:8000/.
#
# Build the image first, then run with a 4-vCPU cap:
#   taskset -c 0-3 docker buildx build --platform linux/amd64 \
#     --resource cpu-quota=400000 --resource cpu-period=100000 \
#     --load -t holygravity:local .
#   taskset -c 0-3 tests/compose_contract_smoke.sh
#
# Every container, network, port mapping, and temporary directory created here
# is removed on exit.
# ==============================================================================
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
QUICK_FILE="$REPO_ROOT/docker-compose.yaml"
FULL_FILE="$REPO_ROOT/docker-compose.full.yaml"
CPU_MASK="${HOLYGRAVITY_CPU_MASK:-0-3}"
IMAGE="${HOLYGRAVITY_IMAGE:-holygravity:local}"
SERVICE="holygravity"
TIMEOUT="${HOLYGRAVITY_SMOKE_TIMEOUT:-300}"
PASSWORD="${HOLYGRAVITY_SMOKE_PASSWORD:-smoke-$(date +%s)-$$-$$}"

# Host identity: match the container dev user to the invoking user so the
# temporary bind mounts stay host-owned and clean up without permission errors.
PUID="${PUID:-$(id -u)}"
PGID="${PGID:-$(id -g)}"

# Separate project name: the normal `holygravity` project is never touched.
REACH_PROJECT="${HOLYGRAVITY_REACH_PROJECT:-holygravity-reach-$$}"
REACH_PORT="${HOLYGRAVITY_REACH_TERMINAL_PORT:-17687}"
# Host side of the dev-app mapping. Defaults to the documented 8000; override
# only to avoid a conflict on the host (the container always serves on 8000).
REACH_DEV_PORT="${HOLYGRAVITY_REACHABILITY_PORT:-8000}"
CONTAINER_DEV_PORT=8000
REACH_CONTAINER_NAME="holygravity-reach-$$"

TMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/holygravity-compose.XXXXXX")"
EMPTY_ENV="$TMP_ROOT/empty.env"
QUICK_JSON="$TMP_ROOT/quick.json"
FULL_JSON="$TMP_ROOT/full.json"
REACH_DIR="$TMP_ROOT/reach"
REACH_FILE="$REACH_DIR/docker-compose.yaml"
REACH_CONTAINER_ID=""
TOUCHED_REACH=0

: > "$EMPTY_ENV"
mkdir -p "$REACH_DIR/workspace" "$REACH_DIR/agent" "$REACH_DIR/terminal"

run_capped() {
    if command -v taskset >/dev/null 2>&1; then
        taskset -c "$CPU_MASK" "$@"
    else
        "$@"
    fi
}

# The full file copied outside the repo still uses `build: context: .`, so the
# project directory must point at REACH_DIR (never the repo root). Volume
# overrides are absolute, so the temp workspace/agent/terminal dirs are used.
reach_compose() {
    run_capped env \
        TTYD_PASSWORD="$PASSWORD" \
        PUID="$PUID" \
        PGID="$PGID" \
        HOLYGRAVITY_IMAGE="$IMAGE" \
        HOLYGRAVITY_CONTAINER_NAME="$REACH_CONTAINER_NAME" \
        HOLYGRAVITY_TERMINAL_PORT="$REACH_PORT" \
        HOLYGRAVITY_WORKSPACE="$REACH_DIR/workspace" \
        HOLYGRAVITY_AGENT_DIR="$REACH_DIR/agent" \
        HOLYGRAVITY_TERMINAL_STATE="$REACH_DIR/terminal" \
        docker compose --project-directory "$REACH_DIR" \
        -p "$REACH_PROJECT" -f "$REACH_FILE" "$@"
}

fail() {
    printf '[compose-contract] FAIL: %s\n' "$*" >&2
    if [ "$TOUCHED_REACH" = "1" ] && [ -f "$REACH_FILE" ]; then
        printf '[compose-contract] --- reachability compose logs ---\n' >&2
        reach_compose logs --no-color --tail 100 >&2 || true
    fi
    exit 1
}

cleanup() {
    local status=$?
    trap - EXIT
    set +e
    if [ -n "$REACH_CONTAINER_ID" ]; then
        docker rm -f "$REACH_CONTAINER_ID" >/dev/null 2>&1 || true
    fi
    if [ "$TOUCHED_REACH" = "1" ] && [ -f "$REACH_FILE" ]; then
        reach_compose down --volumes --remove-orphans >/dev/null 2>&1 || true
    fi
    rm -rf "$TMP_ROOT"
    exit "$status"
}
trap cleanup EXIT

# ------------------------------------------------------------------------------
# Deterministic `config` resolution: unset every overridable value and ignore
# any local .env, so the assertions see the documented defaults.
# ------------------------------------------------------------------------------
compose_config() {
    local file="$1"
    shift
    run_capped env \
        -u HOLYGRAVITY_WORKSPACE \
        -u HOLYGRAVITY_AGENT_DIR \
        -u HOLYGRAVITY_TERMINAL_STATE \
        -u HOLYGRAVITY_TERMINAL_PORT \
        -u HOLYGRAVITY_WEB_PORT \
        -u HOLYGRAVITY_IMAGE \
        -u HOLYGRAVITY_CONTAINER_NAME \
        -u PUID -u PGID -u TZ -u NODE_OPTIONS \
        TTYD_PASSWORD=dummy \
        docker compose --project-directory "$REPO_ROOT" --env-file "$EMPTY_ENV" \
        -f "$file" "$@"
}

# ------------------------------------------------------------------------------
# 1. Both files validate exactly as documented (run from the repo root).
# ------------------------------------------------------------------------------
validate_files() {
    local file
    for file in "$QUICK_FILE" "$FULL_FILE"; do
        printf '[compose-contract] config -q %s\n' "${file#"$REPO_ROOT"/}"
        (
            cd "$REPO_ROOT"
            run_capped env TTYD_PASSWORD=dummy \
                docker compose -f "$file" config -q
        ) || fail "docker compose -f ${file#"$REPO_ROOT"/} config -q failed"
    done
    printf '[compose-contract] both Compose files validate\n'
}

# ------------------------------------------------------------------------------
# 2. Resolve both files to JSON and assert parity plus the security stance.
# ------------------------------------------------------------------------------
check_parity_and_security() {
    compose_config "$QUICK_FILE" config --format json > "$QUICK_JSON" \
        || fail "could not resolve docker-compose.yaml to JSON"
    compose_config "$FULL_FILE" config --format json > "$FULL_JSON" \
        || fail "could not resolve docker-compose.full.yaml to JSON"

    python3 - "$QUICK_JSON" "$FULL_JSON" "$REPO_ROOT" <<'PY' \
        || fail "quick/full Compose parity or security assertion failed"
import json
import os
import sys

quick_path, full_path, repo_root = sys.argv[1:4]
with open(quick_path, encoding="utf-8") as handle:
    quick = json.load(handle)["services"]["holygravity"]
with open(full_path, encoding="utf-8") as handle:
    full = json.load(handle)["services"]["holygravity"]

errors = []


def error(message):
    errors.append(message)


def norm_ports(service):
    return sorted(
        (
            port.get("host_ip"),
            str(port.get("published")),
            port.get("target"),
            port.get("protocol"),
        )
        for port in service.get("ports") or []
    )


def norm_volumes(service):
    return sorted(
        (volume.get("type"), volume.get("source"), volume.get("target"))
        for volume in service.get("volumes") or []
    )


def norm_extra_hosts(service):
    entries = service.get("extra_hosts") or []
    if isinstance(entries, dict):
        return sorted(f"{key}={value}" for key, value in entries.items())
    return sorted(entries)


def norm_env(service):
    return dict(service.get("environment") or {})


# --- Published terminal port -------------------------------------------------
expected_port = ("127.0.0.1", "7681", 7681, "tcp")
if norm_ports(quick) != norm_ports(full):
    error(f"published ports differ: quick={norm_ports(quick)} full={norm_ports(full)}")
for label, service in (("quick", quick), ("full", full)):
    ports = service.get("ports") or []
    if norm_ports(service) != [expected_port]:
        error(
            f"{label}: expected exactly one loopback terminal mapping "
            f"127.0.0.1:7681->7681, got {ports}"
        )
    for port in ports:
        if port.get("host_ip") != "127.0.0.1":
            error(f"{label}: published port is not loopback-only: {port}")

# --- Bind mounts -------------------------------------------------------------
expected_volumes = {
    "/workspace": os.path.abspath(os.path.join(repo_root, "workspace")),
    "/home/dev/.gemini": os.path.abspath(os.path.join(repo_root, "data", "agent")),
    "/home/dev/.local/state": os.path.abspath(
        os.path.join(repo_root, "data", "terminal")
    ),
}
if norm_volumes(quick) != norm_volumes(full):
    error(f"bind mounts differ: quick={norm_volumes(quick)} full={norm_volumes(full)}")
for label, service in (("quick", quick), ("full", full)):
    by_target = {
        volume.get("target"): volume for volume in service.get("volumes") or []
    }
    if len(by_target) != len(expected_volumes):
        error(f"{label}: expected {len(expected_volumes)} bind mounts, got {len(by_target)}")
    for target, source in expected_volumes.items():
        volume = by_target.get(target)
        if volume is None:
            error(f"{label}: missing bind mount for {target}")
            continue
        if volume.get("type") != "bind":
            error(f"{label}: {target} is {volume.get('type')!r}, expected bind")
        if volume.get("source") != source:
            error(
                f"{label}: {target} source {volume.get('source')!r}, "
                f"expected default {source!r}"
            )

# --- Active environment ------------------------------------------------------
required_env = {
    "TTYD_PASSWORD": "dummy",
    "TZ": "UTC",
    "PUID": "1000",
    "PGID": "1000",
    "NODE_OPTIONS": "",
    "AGY_CLI_DISABLE_AUTO_UPDATE": "true",
}
if norm_env(quick) != norm_env(full):
    error(f"active environment differs: quick={norm_env(quick)} full={norm_env(full)}")
for label, service in (("quick", quick), ("full", full)):
    env = norm_env(service)
    for key, value in required_env.items():
        if env.get(key) != value:
            error(f"{label}: environment {key}={env.get(key)!r}, expected {value!r}")

# --- Identity / lifecycle ----------------------------------------------------
expected_scalars = {
    "restart": "unless-stopped",
    "network_mode": "bridge",
}
for field, expected in expected_scalars.items():
    for label, service in (("quick", quick), ("full", full)):
        if service.get(field) != expected:
            error(f"{label}: {field} is {service.get(field)!r}, expected {expected!r}")
if quick.get("restart") != full.get("restart"):
    error("restart policy differs between quick and full")
if quick.get("network_mode") != full.get("network_mode"):
    error("network_mode differs between quick and full")

# shm_size may be emitted as an integer or a string depending on Compose.
def norm_shm(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return value


if norm_shm(quick.get("shm_size")) != norm_shm(full.get("shm_size")):
    error(f"shm_size differs: quick={quick.get('shm_size')!r} full={full.get('shm_size')!r}")
if norm_shm(full.get("shm_size")) != 2 * 1024 ** 3:
    error(f"shm_size is {full.get('shm_size')!r}, expected 2g")
if quick.get("hostname") != "holygravity" or full.get("hostname") != "holygravity":
    error("hostname must be holygravity in both files")

if norm_extra_hosts(quick) != norm_extra_hosts(full):
    error(
        f"extra_hosts differ: quick={norm_extra_hosts(quick)} "
        f"full={norm_extra_hosts(full)}"
    )
if "host.docker.internal=host-gateway" not in norm_extra_hosts(full):
    error("full: host.docker.internal host-gateway mapping is missing")

# --- Forbidden security posture ---------------------------------------------
raw = json.dumps({"quick": quick, "full": full})
for forbidden in ("SYS_ADMIN", "SYS_PTRACE", "seccomp=unconfined"):
    if forbidden in raw:
        error(f"forbidden security setting present in resolved config: {forbidden}")
for label, service in (("quick", quick), ("full", full)):
    if service.get("cap_add"):
        error(f"{label}: cap_add must be absent, got {service.get('cap_add')}")
    if service.get("cap_drop"):
        error(f"{label}: unexpected cap_drop {service.get('cap_drop')}")
    if service.get("security_opt"):
        error(f"{label}: security_opt must be absent, got {service.get('security_opt')}")
    if service.get("privileged"):
        error(f"{label}: privileged must not be set")
    if service.get("network_mode") == "host":
        error(f"{label}: host networking is forbidden")
    for volume in service.get("volumes") or []:
        if volume.get("target") == "/dev/shm":
            error(f"{label}: do not bind-mount /dev/shm; use shm_size instead")

if errors:
    for message in errors:
        print(f"[compose-contract] config error: {message}", file=sys.stderr)
    sys.exit(1)

print(
    "[compose-contract] parity: terminal=127.0.0.1:7681->7681 "
    "mounts=workspace+agent+terminal env=6 keys restart=unless-stopped "
    "shm=2g network=bridge extra_hosts=host-gateway"
)
print(
    "[compose-contract] security: loopback-only ports, no cap_add/security_opt/"
    "privileged, no SYS_ADMIN/SYS_PTRACE/seccomp=unconfined, no host networking"
)
PY
}

# ------------------------------------------------------------------------------
# 3. The commented dev-app port template exists in both files and is inactive.
# ------------------------------------------------------------------------------
check_dev_port_template() {
    local file="$1" label="$2" pattern
    local -a patterns=(
        '127\.0\.0\.1:3000:3000'
        '127\.0\.0\.1:5173:5173'
        '127\.0\.0\.1:4321:4321'
        '127\.0\.0\.1:4173:4173'
        '127\.0\.0\.1:8000:8000'
        'HOLYGRAVITY_WEB_PORT'
    )
    for pattern in "${patterns[@]}"; do
        grep -Eq "^[[:space:]]*#.*${pattern}" "$file" \
            || fail "$label is missing the commented '${pattern}' mapping"
    done
    if grep -Eq '^[[:space:]]*-[[:space:]]*"127\.0\.0\.1:(3000|5173|4321|4173|8000):' "$file"; then
        fail "$label publishes a dev-app port by default; keep the template commented"
    fi
    printf '[compose-contract] %s has the complete commented dev-port template\n' "$label"
}

# ------------------------------------------------------------------------------
# 4. Full-file annotations and required override variables are present.
# ------------------------------------------------------------------------------
check_full_annotations() {
    local marker
    local -a markers=(
        'HOLYGRAVITY_TERMINAL_PORT'
        'HOLYGRAVITY_WEB_PORT'
        'HOLYGRAVITY_WORKSPACE'
        'HOLYGRAVITY_AGENT_DIR'
        'HOLYGRAVITY_TERMINAL_STATE'
        'HOLYGRAVITY_IMAGE'
        'TTYD_PASSWORD'
        'GEMINI_API_KEY'
        'AGY_ADC_AUTH'
        'GOOGLE_APPLICATION_CREDENTIALS'
        'host.docker.internal'
        'host-gateway'
        'shm_size'
        'network_mode'
        'SYS_ADMIN'
        'SYS_PTRACE'
        'seccomp=unconfined'
        '--no-sandbox'
        '--disable-dev-shm-usage'
        'request-review'
        'reverse proxy'
    )
    for marker in "${markers[@]}"; do
        grep -Fq -- "$marker" "$FULL_FILE" \
            || fail "docker-compose.full.yaml is missing the '${marker}' annotation"
    done
    printf '[compose-contract] full file carries %s annotation markers\n' "${#markers[@]}"
}

# ------------------------------------------------------------------------------
# 5. No real secret is committed in the Compose files or .env.example.
# ------------------------------------------------------------------------------
check_no_committed_secrets() {
    python3 - "$QUICK_FILE" "$FULL_FILE" "$REPO_ROOT/.env.example" <<'PY' \
        || fail "a committed file appears to contain a real secret"
import re
import sys

errors = []
patterns = {
    "Google API key": re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "AWS access key": re.compile(r"AKIA[0-9A-Z]{16}"),
}

for path in sys.argv[1:]:
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    for name, pattern in patterns.items():
        if pattern.search(text):
            errors.append(f"{path}: looks like it contains a {name}")

# .env.example must only carry placeholders / empty optional values.
env_example = sys.argv[3]
allowed_placeholders = {
    "TTYD_PASSWORD": {"", "replace-with-a-long-random-password"},
    "GEMINI_API_KEY": {""},
    "GOOGLE_APPLICATION_CREDENTIALS": {""},
}
with open(env_example, encoding="utf-8") as handle:
    for number, line in enumerate(handle, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = re.match(r"([A-Z0-9_]+)=(.*)$", stripped)
        if not match:
            continue
        key, value = match.group(1), match.group(2).strip()
        allowed = allowed_placeholders.get(key)
        if allowed is not None and value not in allowed:
            errors.append(
                f"{env_example}:{number}: {key} has a non-placeholder value"
            )

if errors:
    for message in errors:
        print(f"[compose-contract] secret error: {message}", file=sys.stderr)
    sys.exit(1)
print("[compose-contract] no real secret found in Compose files or .env.example")
PY
}

# ------------------------------------------------------------------------------
# 6. Real reachability: uncomment 8000 in a temp copy, serve from the container,
#    and fetch a sentinel over the host's 127.0.0.1:8000.
# ------------------------------------------------------------------------------
port_in_use() {
    python3 - "$1" <<'PY'
import socket
import sys

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
try:
    sock.bind(("127.0.0.1", int(sys.argv[1])))
except OSError:
    sys.exit(0)  # occupied
finally:
    sock.close()
sys.exit(1)  # free
PY
}

check_reachability() {
    local sentinel sentinel_body deadline running body
    sentinel="reachability-sentinel-$$.txt"
    sentinel_body="holygravity-reachability-ok-$$"

    if port_in_use "$REACH_DEV_PORT"; then
        fail "host port ${REACH_DEV_PORT} is already in use; free it or set HOLYGRAVITY_REACHABILITY_PORT"
    fi
    if port_in_use "$REACH_PORT"; then
        fail "host port ${REACH_PORT} is already in use; set HOLYGRAVITY_REACH_TERMINAL_PORT"
    fi

    cp "$FULL_FILE" "$REACH_FILE"
    # Uncomment only the documented 8000 mapping; 3000/5173/4321/4173 stay
    # commented so the contract check above is not weakened.
    sed -E -i \
        's|^([[:space:]]*)#[[:space:]]*(- "127\.0\.0\.1:8000:8000".*)$|\1\2|' \
        "$REACH_FILE"
    grep -Eq '^[[:space:]]*- "127\.0\.0\.1:8000:8000"' "$REACH_FILE" \
        || fail "could not uncomment the 8000 mapping in the temporary Compose file"
    if [ "$REACH_DEV_PORT" != "8000" ]; then
        sed -E -i \
            "s|127\\.0\\.0\\.1:8000:8000|127.0.0.1:${REACH_DEV_PORT}:8000|" \
            "$REACH_FILE"
    fi

    printf 'holygravity-reachability-ok-%s\n' "$$" \
        > "$REACH_DIR/workspace/$sentinel" \
        || fail "could not write the host workspace sentinel"

    TOUCHED_REACH=1
    printf '[compose-contract] reachability: project=%s terminal=%s dev=%s:%s\n' \
        "$REACH_PROJECT" "$REACH_PORT" "$REACH_DEV_PORT" "$CONTAINER_DEV_PORT"
    reach_compose up -d --no-build || fail "reachability compose up failed"

    REACH_CONTAINER_ID="$(reach_compose ps -q "$SERVICE")"
    [ -n "$REACH_CONTAINER_ID" ] || fail "reachability compose did not start a container"

    deadline=$((SECONDS + TIMEOUT))
    while :; do
        running="$(docker inspect -f '{{.State.Running}}' "$REACH_CONTAINER_ID" 2>/dev/null || echo false)"
        [ "$running" = "true" ] || fail "reachability container exited before it was ready"
        if docker exec "$REACH_CONTAINER_ID" true >/dev/null 2>&1; then
            break
        fi
        [ "$SECONDS" -lt "$deadline" ] || fail "reachability container did not accept exec within ${TIMEOUT}s"
        sleep 1
    done

    docker exec -d -u dev -w /workspace -e HOME=/home/dev "$REACH_CONTAINER_ID" \
        python3 -m http.server "$CONTAINER_DEV_PORT" --bind 0.0.0.0 \
        || fail "could not start the in-container dev server"

    deadline=$((SECONDS + TIMEOUT))
    body=""
    while :; do
        body="$(curl -fsS --max-time 3 \
            "http://127.0.0.1:${REACH_DEV_PORT}/${sentinel}" 2>/dev/null || true)"
        if [ -n "$body" ]; then
            break
        fi
        running="$(docker inspect -f '{{.State.Running}}' "$REACH_CONTAINER_ID" 2>/dev/null || echo false)"
        [ "$running" = "true" ] || fail "reachability container exited while waiting for the dev server"
        [ "$SECONDS" -lt "$deadline" ] \
            || fail "host could not reach the in-container dev server on 127.0.0.1:${REACH_DEV_PORT} within ${TIMEOUT}s"
        sleep 1
    done
    case "$body" in
        *"$sentinel_body"*) ;;
        *) fail "sentinel response over 127.0.0.1:${REACH_DEV_PORT} had unexpected content: ${body}" ;;
    esac
    printf '[compose-contract] host curl http://127.0.0.1:%s/%s -> %s\n' \
        "$REACH_DEV_PORT" "$sentinel" "$sentinel_body"

    reach_compose down --volumes --remove-orphans >/dev/null 2>&1 || true
    REACH_CONTAINER_ID=""
    TOUCHED_REACH=0
    printf '[compose-contract] reachability PASS: container dev server reachable from the host\n'
}

# ------------------------------------------------------------------------------
# Run.
# ------------------------------------------------------------------------------
docker image inspect "$IMAGE" >/dev/null 2>&1 \
    || fail "image '$IMAGE' not found; build it first (see tests/compose_contract_smoke.sh header)"

printf '[compose-contract] image=%s PUID=%s PGID=%s\n' "$IMAGE" "$PUID" "$PGID"

validate_files
check_parity_and_security
check_dev_port_template "$QUICK_FILE" "docker-compose.yaml"
check_dev_port_template "$FULL_FILE" "docker-compose.full.yaml"
check_full_annotations
check_no_committed_secrets
check_reachability

printf '[compose-contract] PASS: config=quick+full parity=ports/mounts/env/restart/shm/network security=loopback+nocaps dev-port-template=complete reachability=host-127.0.0.1:%s\n' \
    "$REACH_DEV_PORT"
