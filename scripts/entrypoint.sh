#!/bin/bash
# ==============================================================================
# HolyGravity — container entrypoint
#
# Runs as PID 1 before s6-overlay. It prepares UID/GID mapping, bind-mount
# directories, and terminal configuration, then hands off to /init.
# ==============================================================================
set -Eeuo pipefail

DEV_USER="dev"
DEV_HOME="/home/dev"
WORKSPACE_DIR="/workspace"
TERMINAL_STATE_DIR="$DEV_HOME/.local/state"
AGENT_STATE_DIR="$DEV_HOME/.gemini"
AGENT_CLI_DIR="$AGENT_STATE_DIR/antigravity-cli"
TMUX_CONF_SRC="/usr/local/share/holygravity/tmux.conf"
TMUX_CONF_DST="$DEV_HOME/.tmux.conf"

log() { printf '[entrypoint] %s\n' "$*"; }

is_root() { [ "$(id -u)" -eq 0 ]; }

normalize_id() {
    # $1 = value, $2 = label, $3 = fallback
    local value="${1:-}"
    local label="$2"
    local fallback="$3"
    if ! [[ "$value" =~ ^[0-9]+$ ]] || [ "$value" -lt 1 ] || [ "$value" -gt 4294967294 ]; then
        printf '[entrypoint] WARNING: invalid %s %s - using %s\n' "$label" "'${value:-<unset>}'" "$fallback" >&2
        printf '%s\n' "$fallback"
        return
    fi
    printf '%s\n' "$value"
}

prepare_dir() {
    # Prepare a runtime state directory with the mapped ownership when root.
    local path="$1"
    mkdir -p "$path"
    if is_root; then
        chown "$PUID:$PGID" "$path"
    fi
}

if [ -z "${TTYD_PASSWORD:-}" ]; then
    log "ERROR: TTYD_PASSWORD is required; there is no default password."
    log "Set TTYD_PASSWORD in the environment (see .env.example) and restart."
    exit 1
fi

if [ ! -x "$DEV_HOME/.local/bin/agy" ]; then
    log "ERROR: agy is missing or not executable at $DEV_HOME/.local/bin/agy."
    exit 1
fi

PUID="$(normalize_id "${PUID:-1000}" PUID 1000)"
PGID="$(normalize_id "${PGID:-1000}" PGID 1000)"

# ---------- Foundational UID/GID remapping ----------
# Full ownership repair of user-provided trees is tracked separately (#23).
if is_root; then
    current_uid="$(id -u "$DEV_USER")"
    current_gid="$(id -g "$DEV_USER")"
    if [ "$PGID" != "$current_gid" ]; then
        log "Changing ${DEV_USER} GID from ${current_gid} to ${PGID}"
        groupmod -o -g "$PGID" "$DEV_USER"
    fi
    if [ "$PUID" != "$current_uid" ]; then
        log "Changing ${DEV_USER} UID from ${current_uid} to ${PUID}"
        usermod -o -u "$PUID" "$DEV_USER"
    fi
    chown "$PUID:$PGID" "$DEV_HOME"
else
    log "Non-root startup; skipping UID/GID remapping and ownership repair"
fi

# ---------- Directories ----------
prepare_dir "$WORKSPACE_DIR"
prepare_dir "$AGENT_STATE_DIR"
prepare_dir "$AGENT_CLI_DIR"
prepare_dir "$DEV_HOME/.local"
prepare_dir "$TERMINAL_STATE_DIR"

# Agent state includes the OAuth token; keep the directories traversable and
# deterministically owned. The token itself is created by agy (mode 0600) and
# is never created or rewritten here. Directory mode 0755 matches agy's own
# default and keeps host bind mounts usable by the mapped PUID/PGID.
for state_dir in "$AGENT_STATE_DIR" "$AGENT_CLI_DIR" "$TERMINAL_STATE_DIR"; do
    chmod 0755 "$state_dir" 2>/dev/null || true
done

# ---------- Terminal configuration ----------
if [ ! -e "$TMUX_CONF_DST" ]; then
    install -m 0644 "$TMUX_CONF_SRC" "$TMUX_CONF_DST"
    if is_root; then
        chown "$PUID:$PGID" "$TMUX_CONF_DST"
    fi
    log "Seeded tmux configuration at $TMUX_CONF_DST"
fi

log "Starting s6-overlay..."
exec /init "$@"
