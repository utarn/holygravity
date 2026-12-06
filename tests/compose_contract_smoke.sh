#!/usr/bin/env bash
# ==============================================================================
# HolyGravity — Compose contract smoke check
#
# Verifies the two Compose surfaces without touching the normal `holygravity`
# project:
#   - `docker compose -f <file> config -q` validates for both files
#   - quick/full parity: both services (`holygravity` and `postgres`), terminal
#     port mapping, the six bind mounts plus the gemini named volume, the
#     Postgres named volume
#     (`/var/lib/postgresql`), the active environments, restart, shm_size,
#     user-defined bridge network, extra_hosts, depends_on, and healthcheck
#   - every published port is loopback-only; no host networking, SYS_ADMIN,
#     SYS_PTRACE, seccomp=unconfined, cap_add, security_opt, or privileged on
#     any service
#   - both files publish the thirteen loopback dev-server ports by default
#     (3000, 5173-5175, 4321-4323, 4173-4175, 8000-8002) plus the loopback-only
#     HOLYGRAVITY_WEB_PORT and HOLYGRAVITY_POSTGRES_PORT mappings
#   - the full file's annotations/override variables are present and no secret
#     is committed
#   - real reachability: the already-active 8000 mapping is used in a temporary
#     copy of docker-compose.full.yaml, a separate Compose project starts, a dev
#     server runs inside the container, the host fetches a sentinel file over
#     http://127.0.0.1:8000/, and `psql` inside `holygravity` queries the
#     companion `postgres` service over the bridge network. The temporary copy
#     drops the optional web and Postgres host mappings to avoid host conflicts.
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
mkdir -p "$REACH_DIR/workspace" "$REACH_DIR/agent" "$REACH_DIR/terminal" \
    "$REACH_DIR/gh" "$REACH_DIR/glab" "$REACH_DIR/bdata" "$REACH_DIR/git"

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
        HOLYGRAVITY_PUBLISHED_PORTS="${REACH_DEV_PORT}:${CONTAINER_DEV_PORT}" \
        HOLYGRAVITY_WORKSPACE="$REACH_DIR/workspace" \
        HOLYGRAVITY_AGENT_DIR="$REACH_DIR/agent" \
        HOLYGRAVITY_TERMINAL_STATE="$REACH_DIR/terminal" \
        HOLYGRAVITY_GH_CONFIG_DIR="$REACH_DIR/gh" \
        HOLYGRAVITY_GLAB_CONFIG_DIR="$REACH_DIR/glab" \
        HOLYGRAVITY_BDATA_CONFIG_DIR="$REACH_DIR/bdata" \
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
        -u HOLYGRAVITY_GH_CONFIG_DIR \
        -u HOLYGRAVITY_GLAB_CONFIG_DIR \
        -u HOLYGRAVITY_BDATA_CONFIG_DIR \
        -u HOLYGRAVITY_DOCKER_SOCKET \
        -u HOLYGRAVITY_TERMINAL_PORT \
        -u HOLYGRAVITY_WEB_PORT \
        -u HOLYGRAVITY_PUBLISHED_PORTS \
        -u HOLYGRAVITY_IMAGE \
        -u HOLYGRAVITY_CONTAINER_NAME \
        -u HOLYGRAVITY_POSTGRES_IMAGE \
        -u HOLYGRAVITY_POSTGRES_CONTAINER_NAME \
        -u HOLYGRAVITY_POSTGRES_PORT \
        -u POSTGRES_USER -u POSTGRES_PASSWORD -u POSTGRES_DB \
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
    quick_doc = json.load(handle)
with open(full_path, encoding="utf-8") as handle:
    full_doc = json.load(handle)

errors = []


def error(message):
    errors.append(message)


expected_services = ["holygravity", "postgres"]
for label, doc in (("quick", quick_doc), ("full", full_doc)):
    services = sorted((doc.get("services") or {}).keys())
    if services != expected_services:
        error(f"{label}: expected services {expected_services}, got {services}")

quick = (quick_doc.get("services") or {}).get("holygravity") or {}
full = (full_doc.get("services") or {}).get("holygravity") or {}
quick_pg = (quick_doc.get("services") or {}).get("postgres") or {}
full_pg = (full_doc.get("services") or {}).get("postgres") or {}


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


def norm_networks(service):
    nets = service.get("networks") or {}
    if isinstance(nets, dict):
        return sorted(nets.keys())
    return sorted(nets)


# --- Published ports ---------------------------------------------------------
dev_ports = [3000, 5173, 5174, 5175, 4321, 4322, 4323, 4173, 4174, 4175, 8000, 8001, 8002]
expected_ports = sorted(
    [
        ("127.0.0.1", "7681", 7681, "tcp"),
        ("127.0.0.1", "8080", 8080, "tcp"),
        ("127.0.0.1", "2222", 22, "tcp"),
    ]
    + [("127.0.0.1", str(port), port, "tcp") for port in dev_ports]
)
if norm_ports(quick) != norm_ports(full):
    error(f"published ports differ: quick={norm_ports(quick)} full={norm_ports(full)}")
for label, service in (("quick", quick), ("full", full)):
    ports = service.get("ports") or []
    if norm_ports(service) != expected_ports:
        error(
            f"{label}: expected the loopback terminal, web port, and thirteen "
            f"dev ports, got {ports}"
        )
    for port in ports:
        if port.get("host_ip") != "127.0.0.1":
            error(f"{label}: published port is not loopback-only: {port}")

# --- Bind mounts and named volumes (holygravity) -----------------------------
expected_volumes = {
    "/workspace": os.path.abspath(os.path.join(repo_root, "workspace")),
    "/home/dev/.local/state": os.path.abspath(
        os.path.join(repo_root, "data", "terminal")
    ),
    "/home/dev/.config/gh": os.path.abspath(os.path.join(repo_root, "data", "gh")),
    "/home/dev/.config/glab-cli": os.path.abspath(
        os.path.join(repo_root, "data", "glab")
    ),
    "/home/dev/.config/brightdata-cli": os.path.abspath(
        os.path.join(repo_root, "data", "bdata")
    ),
    "/home/dev/.config/git": os.path.abspath(os.path.join(repo_root, "data", "git")),
}
expected_named_volumes = {
    "/home/dev/.gemini": "gemini",
}
full_expected_volumes = {
    **expected_volumes,
    "/var/run/docker.sock": "/var/run/docker.sock",
}
full_core_volumes = [
    entry for entry in norm_volumes(full) if entry[2] != "/var/run/docker.sock"
]
if norm_volumes(quick) != full_core_volumes:
    error(
        f"core volumes differ: quick={norm_volumes(quick)} "
        f"full(core)={full_core_volumes}"
    )
for label, service, expected_map in (
    ("quick", quick, expected_volumes),
    ("full", full, full_expected_volumes),
):
    by_target = {
        volume.get("target"): volume for volume in service.get("volumes") or []
    }
    expected_count = len(expected_map) + len(expected_named_volumes)
    if len(by_target) != expected_count:
        error(f"{label}: expected {expected_count} volumes, got {len(by_target)}")
    for target, source in expected_map.items():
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
    for target, source in expected_named_volumes.items():
        volume = by_target.get(target)
        if volume is None:
            error(f"{label}: missing named volume for {target}")
            continue
        if volume.get("type") != "volume":
            error(f"{label}: {target} is {volume.get('type')!r}, expected volume")
        if volume.get("source") != source:
            error(
                f"{label}: {target} source {volume.get('source')!r}, "
                f"expected named volume {source!r}"
            )

# --- Active environment (holygravity) ----------------------------------------
required_env = {
    "TTYD_PASSWORD": "dummy",
    "TZ": "UTC",
    "PUID": "1000",
    "PGID": "1000",
    "NODE_OPTIONS": "",
    "AGY_CLI_DISABLE_AUTO_UPDATE": "true",
    "HOLYGRAVITY_PUBLISHED_PORTS": "3000,5173,5174,5175,4321,4322,4323,4173,4174,4175,8000,8001,8002",
    "PGHOST": "postgres",
    "PGPORT": "5432",
    "PGUSER": "holygravity",
    "PGPASSWORD": "holygravity-dev",
    "PGDATABASE": "holygravity",
    "DATABASE_URL": "postgresql://holygravity:holygravity-dev@postgres:5432/holygravity",
}
if norm_env(quick) != norm_env(full):
    error(f"active environment differs: quick={norm_env(quick)} full={norm_env(full)}")
for label, service in (("quick", quick), ("full", full)):
    env = norm_env(service)
    for key, value in required_env.items():
        if env.get(key) != value:
            error(f"{label}: environment {key}={env.get(key)!r}, expected {value!r}")

# --- Identity / lifecycle / networking (holygravity) -------------------------
for label, service in (("quick", quick), ("full", full)):
    if service.get("restart") != "unless-stopped":
        error(f"{label}: restart is {service.get('restart')!r}, expected 'unless-stopped'")
    if norm_networks(service) != ["holygravity"]:
        error(f"{label}: holygravity networks={norm_networks(service)}, expected ['holygravity']")
    dep_pg = (service.get("depends_on") or {}).get("postgres") or {}
    if dep_pg.get("condition") != "service_healthy":
        error(f"{label}: holygravity must depend on postgres with condition=service_healthy, got {dep_pg!r}")
if quick.get("restart") != full.get("restart"):
    error("restart policy differs between quick and full")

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

# --- Companion PostgreSQL service parity -------------------------------------
required_pg_env = {
    "TZ": "UTC",
    "POSTGRES_USER": "holygravity",
    "POSTGRES_PASSWORD": "holygravity-dev",
    "POSTGRES_DB": "holygravity",
}
if norm_env(quick_pg) != norm_env(full_pg):
    error(f"postgres environment differs: quick={norm_env(quick_pg)} full={norm_env(full_pg)}")
if norm_volumes(quick_pg) != norm_volumes(full_pg):
    error(f"postgres volumes differ: quick={norm_volumes(quick_pg)} full={norm_volumes(full_pg)}")
if norm_ports(quick_pg) != norm_ports(full_pg):
    error(f"postgres ports differ: quick={norm_ports(quick_pg)} full={norm_ports(full_pg)}")
if quick_pg.get("healthcheck") != full_pg.get("healthcheck"):
    error(f"postgres healthcheck differs: quick={quick_pg.get('healthcheck')} full={full_pg.get('healthcheck')}")
for label, pg in (("quick", quick_pg), ("full", full_pg)):
    if pg.get("image") != "postgres:19.0-trixie":
        error(f"{label}: postgres image is {pg.get('image')!r}, expected 'postgres:19.0-trixie'")
    if pg.get("container_name") != "holygravity-postgres":
        error(f"{label}: postgres container_name is {pg.get('container_name')!r}, expected 'holygravity-postgres'")
    if pg.get("hostname") != "postgres":
        error(f"{label}: postgres hostname is {pg.get('hostname')!r}, expected 'postgres'")
    if pg.get("restart") != "unless-stopped":
        error(f"{label}: postgres restart is {pg.get('restart')!r}, expected 'unless-stopped'")
    if norm_shm(pg.get("shm_size")) != 256 * 1024 ** 2:
        error(f"{label}: postgres shm_size is {pg.get('shm_size')!r}, expected 256m")
    if norm_networks(pg) != ["holygravity"]:
        error(f"{label}: postgres networks={norm_networks(pg)}, expected ['holygravity']")
    pg_ports = norm_ports(pg)
    expected_pg_ports = [("127.0.0.1", "5432", 5432, "tcp")]
    if pg_ports != expected_pg_ports:
        error(f"{label}: postgres ports={pg_ports}, expected {expected_pg_ports}")
    if norm_volumes(pg) != [("volume", "postgres_data", "/var/lib/postgresql")]:
        error(
            f"{label}: postgres must mount named volume postgres_data:/var/lib/postgresql "
            f"(PG 18+ layout), got {norm_volumes(pg)}"
        )
    pg_env = norm_env(pg)
    for key, value in required_pg_env.items():
        if pg_env.get(key) != value:
            error(f"{label}: postgres environment {key}={pg_env.get(key)!r}, expected {value!r}")
    hc_test = " ".join((pg.get("healthcheck") or {}).get("test") or [])
    if "pg_isready" not in hc_test:
        error(f"{label}: postgres healthcheck must run pg_isready, got {hc_test!r}")

# --- Top-level bridge network and named volume -------------------------------
for label, doc in (("quick", quick_doc), ("full", full_doc)):
    net = (doc.get("networks") or {}).get("holygravity") or {}
    if net.get("driver") != "bridge":
        error(f"{label}: top-level network holygravity driver is {net.get('driver')!r}, expected 'bridge'")
    if "postgres_data" not in (doc.get("volumes") or {}):
        error(f"{label}: top-level named volume postgres_data is missing")

# --- Forbidden security posture (all services) -------------------------------
raw = json.dumps({"quick": quick_doc, "full": full_doc})
for forbidden in ("SYS_ADMIN", "SYS_PTRACE", "seccomp=unconfined"):
    if forbidden in raw:
        error(f"forbidden security setting present in resolved config: {forbidden}")
for label, doc in (("quick", quick_doc), ("full", full_doc)):
    for svc_name, service in (doc.get("services") or {}).items():
        for port in service.get("ports") or []:
            if port.get("host_ip") != "127.0.0.1":
                error(f"{label}.{svc_name}: published port is not loopback-only: {port}")
            if port.get("target") == 22 and (
                port.get("host_ip") != "127.0.0.1"
                or str(port.get("published")) != "2222"
            ):
                error(
                    f"{label}.{svc_name}: SSH must only be published as "
                    f"127.0.0.1:2222:22, got {port}"
                )
        if service.get("cap_add"):
            error(f"{label}.{svc_name}: cap_add must be absent, got {service.get('cap_add')}")
        if service.get("cap_drop"):
            error(f"{label}.{svc_name}: unexpected cap_drop {service.get('cap_drop')}")
        if service.get("security_opt"):
            error(f"{label}.{svc_name}: security_opt must be absent, got {service.get('security_opt')}")
        if service.get("privileged"):
            error(f"{label}.{svc_name}: privileged must not be set")
        if service.get("network_mode") == "host":
            error(f"{label}.{svc_name}: host networking is forbidden")
        for volume in service.get("volumes") or []:
            if volume.get("target") == "/dev/shm":
                error(f"{label}.{svc_name}: do not bind-mount /dev/shm; use shm_size instead")

if errors:
    for message in errors:
        print(f"[compose-contract] config error: {message}", file=sys.stderr)
    sys.exit(1)

print(
    "[compose-contract] parity: terminal=127.0.0.1:7681->7681 web=127.0.0.1:8080->8080 "
    "postgres=127.0.0.1:5432->5432 "
    "mounts=6(quick)+docker.sock(full)+gemini(named) env=13 keys "
    "postgres=19.0-trixie(postgres_data:/var/lib/postgresql,shm=256m,pg_isready) "
    "restart=unless-stopped shm=2g network=bridge(holygravity) extra_hosts=host-gateway"
)
print(
    "[compose-contract] security: loopback-only ports (terminal, thirteen dev, "
    "web, SSH 2222, postgres), "
    "no cap_add/security_opt/privileged, no SYS_ADMIN/SYS_PTRACE/seccomp=unconfined, "
    "no host networking"
)
PY
}

# ------------------------------------------------------------------------------
# 3. The thirteen dev-app ports, the web port, SSH, and the Postgres host port
#    are all published on loopback by default in both files.
# ------------------------------------------------------------------------------
check_dev_ports() {
    local file="$1" label="$2" pattern
    local -a active=(
        '127\.0\.0\.1:3000:3000'
        '127\.0\.0\.1:5173:5173' '127\.0\.0\.1:5174:5174' '127\.0\.0\.1:5175:5175'
        '127\.0\.0\.1:4321:4321' '127\.0\.0\.1:4322:4322' '127\.0\.0\.1:4323:4323'
        '127\.0\.0\.1:4173:4173' '127\.0\.0\.1:4174:4174' '127\.0\.0\.1:4175:4175'
        '127\.0\.0\.1:8000:8000' '127\.0\.0\.1:8001:8001' '127\.0\.0\.1:8002:8002'
    )
    for pattern in "${active[@]}"; do
        grep -Eq "^[[:space:]]*-[[:space:]]*\"${pattern}\"" "$file" \
            || fail "$label is missing the active '${pattern}' mapping"
    done
    grep -Eq '^[[:space:]]*-[[:space:]]*"127\.0\.0\.1:\$\{HOLYGRAVITY_WEB_PORT:-8080\}:\$\{HOLYGRAVITY_WEB_PORT:-8080\}"' "$file" \
        || fail "$label must publish the active HOLYGRAVITY_WEB_PORT mapping"
    grep -Eq '^[[:space:]]*-[[:space:]]*"127\.0\.0\.1:\$\{HOLYGRAVITY_POSTGRES_PORT:-5432\}:5432"' "$file" \
        || fail "$label must publish the active HOLYGRAVITY_POSTGRES_PORT mapping"
    grep -Eq '^[[:space:]]*-[[:space:]]*"127\.0\.0\.1:2222:22"' "$file" \
        || fail "$label must publish SSH on loopback host port 2222"
    printf '[compose-contract] %s publishes the dev ports plus web, SSH, and Postgres mappings\n' "$label"
}

# ------------------------------------------------------------------------------
# 4. Full-file annotations and required override variables are present.
# ------------------------------------------------------------------------------
check_full_annotations() {
    local marker
    local -a markers=(
        'HOLYGRAVITY_TERMINAL_PORT'
        'HOLYGRAVITY_WEB_PORT'
        'HOLYGRAVITY_PUBLISHED_PORTS'
        'HOLYGRAVITY_WORKSPACE'
        'HOLYGRAVITY_AGENT_DIR'
        'HOLYGRAVITY_TERMINAL_STATE'
        'HOLYGRAVITY_GH_CONFIG_DIR'
        'HOLYGRAVITY_GLAB_CONFIG_DIR'
        'HOLYGRAVITY_BDATA_CONFIG_DIR'
        'HOLYGRAVITY_GIT_CONFIG_DIR'
        'HOLYGRAVITY_DOCKER_SOCKET'
        '/var/run/docker.sock'
        'HOLYGRAVITY_IMAGE'
        'HOLYGRAVITY_POSTGRES_IMAGE'
        'HOLYGRAVITY_POSTGRES_CONTAINER_NAME'
        'HOLYGRAVITY_POSTGRES_PORT'
        'POSTGRES_USER'
        'POSTGRES_PASSWORD'
        'POSTGRES_DB'
        'DATABASE_URL'
        '/var/lib/postgresql'
        'pg_isready'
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
    # `mdmt` is the documented public default, not a real secret.
    "TTYD_PASSWORD": {"", "replace-with-a-long-random-password", "mdmt"},
    "POSTGRES_PASSWORD": {"", "replace-with-a-postgres-password"},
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
# 6. Real reachability: use the already-active 8000 mapping in a temp copy,
#    serve from the container, and fetch a sentinel over the host's
#    127.0.0.1:8000. The temporary copy comments out the other twelve dev
#    mappings, the web port, and the Postgres host port so the preflight only
#    needs the two ports this check uses; production Compose files keep every
#    mapping active.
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
    local sentinel sentinel_body deadline running body pg_probe ports_rule docker_probe port
    sentinel="reachability-sentinel-$$.txt"
    sentinel_body="holygravity-reachability-ok-$$"

    if port_in_use "$REACH_DEV_PORT"; then
        fail "host port ${REACH_DEV_PORT} is already in use; free it or set HOLYGRAVITY_REACHABILITY_PORT"
    fi
    if port_in_use "$REACH_PORT"; then
        fail "host port ${REACH_PORT} is already in use; set HOLYGRAVITY_REACH_TERMINAL_PORT"
    fi

    cp "$FULL_FILE" "$REACH_FILE"
    # The documented 8000 mapping is active by default; assert it before
    # rewriting only its host side when a conflict-free port is requested.
    grep -Eq '^[[:space:]]*- "127\.0\.0\.1:8000:8000"' "$REACH_FILE" \
        || fail "the 8000 mapping must be active in docker-compose.full.yaml"
    # The reachability preflight checks only the 8000 mapping and the terminal
    # port. Comment out the other twelve dev mappings, the web port, SSH, and the
    # Postgres host port in this temporary copy so an occupied host port
    # elsewhere cannot block the check. The production Compose files keep every
    # mapping active.
    for port in 3000 5173 5174 5175 4321 4322 4323 4173 4174 4175 8001 8002; do
        sed -E -i \
            "s|^([[:space:]]*)- \"127\\.0\\.0\\.1:${port}:${port}\"|\\1# - \"127.0.0.1:${port}:${port}\"|" \
            "$REACH_FILE"
    done
    sed -E -i \
        's|^([[:space:]]*)- "127\.0\.0\.1:2222:22"|\1# - "127.0.0.1:2222:22"|' \
        "$REACH_FILE"
    # shellcheck disable=SC2016  # ${...} stays literal for Compose substitution
    sed -E -i \
        's|^([[:space:]]*)- "127\.0\.0\.1:\$\{HOLYGRAVITY_WEB_PORT:-8080\}:\$\{HOLYGRAVITY_WEB_PORT:-8080\}"|\1# - "127.0.0.1:${HOLYGRAVITY_WEB_PORT:-8080}:${HOLYGRAVITY_WEB_PORT:-8080}"|' \
        "$REACH_FILE"
    # shellcheck disable=SC2016  # ${...} stays literal for Compose substitution
    sed -E -i \
        '/^  postgres:/,/^networks:/ { s|^([[:space:]]*)ports:|\1# ports:|; s|^([[:space:]]*)- "127\.0\.0\.1:\$\{HOLYGRAVITY_POSTGRES_PORT:-5432\}:5432"|\1# - "127.0.0.1:${HOLYGRAVITY_POSTGRES_PORT:-5432}:5432"| }' \
        "$REACH_FILE"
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

    pg_probe="$(docker exec -u dev -e HOME=/home/dev "$REACH_CONTAINER_ID" \
        psql -Atqc "SELECT current_database() || ':' || current_user || ':ok'" 2>&1 || true)"
    [ "$pg_probe" = "holygravity:holygravity:ok" ] \
        || fail "psql connectivity from holygravity to postgres failed: ${pg_probe}"
    printf '[compose-contract] postgres connectivity: %s\n' "$pg_probe"

    ports_rule="$(docker exec -u dev -e HOME=/home/dev "$REACH_CONTAINER_ID" \
        cat /home/dev/.gemini/config/rules/holygravity-ports.md 2>&1 || true)"
    printf '%s\n' "$ports_rule" | grep -Fq "| 1 | ${CONTAINER_DEV_PORT} | 127.0.0.1:${REACH_DEV_PORT} | tcp |" \
        || fail "holygravity-ports.md missing expected published port entry: ${ports_rule}"
    printf '[compose-contract] ports rule verified: %s->%s\n' "$REACH_DEV_PORT" "$CONTAINER_DEV_PORT"

    docker_probe="$(docker exec -u dev -e HOME=/home/dev "$REACH_CONTAINER_ID" \
        docker version --format '{{.Client.Version}}/{{.Server.Version}}' 2>&1 || true)"
    printf '%s\n' "$docker_probe" | grep -Eq '^[0-9]+\.[0-9]+.*/[0-9]+\.[0-9]+' \
        || fail "in-container docker socket access as dev failed: ${docker_probe}"
    printf '[compose-contract] in-container docker access: %s\n' "$docker_probe"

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
check_dev_ports "$QUICK_FILE" "docker-compose.yaml"
check_dev_ports "$FULL_FILE" "docker-compose.full.yaml"
check_full_annotations
check_no_committed_secrets
check_reachability

printf '[compose-contract] PASS: config=quick+full parity=ports/mounts/env/restart/shm/network security=loopback+nocaps ports=terminal+thirteen-dev+web+ssh+postgres reachability=host-127.0.0.1:%s\n' \
    "$REACH_DEV_PORT"
