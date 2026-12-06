# Configuration reference

This page lists every environment variable, published port, and mount that ships
with HolyGravity. Defaults match [`.env.example`](../.env.example),
[`docker-compose.yaml`](../docker-compose.yaml), and
[`docker-compose.full.yaml`](../docker-compose.full.yaml). Copy `.env.example` to
`.env` and edit it; Compose reads `.env` from the repository root automatically.

Run Compose from the repository root because the default bind-mount paths are
relative to it.

## Environment variables

### Terminal and runtime

| Variable | Default | Meaning / override |
| --- | --- | --- |
| `TTYD_PASSWORD` | `mdmt` | HTTP Basic auth password for every terminal path. Compose falls back to `mdmt` when it is unset; change it to a long random value, e.g. `openssl rand -base64 24`, on any shared or non-loopback host. |
| `PUID` | `1000` | Host UID mapped onto the container `dev` user for bind-mount ownership. On Linux set it to `id -u`. `0` is rejected and replaced with `1000`. |
| `PGID` | `1000` | Host GID mapped onto `dev`. On Linux set it to `id -g`. `0` is rejected and replaced with `1000`. |
| `TZ` | `UTC` | Container timezone (for example `America/New_York`). |
| `NODE_OPTIONS` | empty | Node.js runtime options, e.g. `--max-old-space-size=4096`. |
| `AGY_CLI_DISABLE_AUTO_UPDATE` | `true` | Set by both Compose files; keeps the pinned `agy` binary from self-updating at runtime. Leave it at `true` unless you deliberately want an unpinned CLI. |

### Terminal routing and images

| Variable | Default | Meaning / override |
| --- | --- | --- |
| `HOLYGRAVITY_TERMINAL_PORT` | `7681` | Host port for the browser terminal. The container side is fixed at `7681`. Published on `127.0.0.1` only. |
| `HOLYGRAVITY_WEB_PORT` | `8080` | Host and container port used by the active `HOLYGRAVITY_WEB_PORT` mapping. The app inside the container must listen on the same port. Loopback-bound like every other port. |
| `HOLYGRAVITY_PUBLISHED_PORTS` | `3000,5173,5174,5175,4321,4322,4323,4173,4174,4175,8000,8001,8002` | Comma- or whitespace-separated list of published application ports. The thirteen dev-server ports are published by default, and an unset value (or one absent from `.env`) resolves to the same list. Change it only when you alter the Compose mappings (for example `13000:3000`) so the entrypoint writes `~/.gemini/config/rules/holygravity-ports.md` with the matching preference order. Set it to an explicitly empty value (`HOLYGRAVITY_PUBLISHED_PORTS=`) to write no rule and remove a HolyGravity-managed one. |
| `HOLYGRAVITY_IMAGE` | `holygravity:local` | Image tag Compose runs. Override to pin a published tag or an image built elsewhere. The setup scripts write `registry2.zarimpun.com/ddmt/holygravity:latest` for a new `.env` and update an existing `.env` to that tag when it differs. |
| `HOLYGRAVITY_CONTAINER_NAME` | `holygravity` | Container name. Override when running a second instance beside the normal stack. |

### Bind-mount roots

| Variable | Default | Meaning / override |
| --- | --- | --- |
| `HOLYGRAVITY_WORKSPACE` | `./workspace` | Host directory mounted at `/workspace`; your projects and the container working directory. Absolute or relative. |
| `HOLYGRAVITY_AGENT_DIR` | `gemini` | Docker named volume mounted at `/home/dev/.gemini`; OAuth token, CLI settings, and agent state. Set it to a host path containing `/` (for example `./data/agent`) to bind-mount a host directory instead. |
| `HOLYGRAVITY_TERMINAL_STATE` | `./data/terminal` | Host directory mounted at `/home/dev/.local/state`; terminal/tmux state kept separate from agent state. |
| `HOLYGRAVITY_GH_CONFIG_DIR` | `./data/gh` | Host directory mounted at `/home/dev/.config/gh`; persisted GitHub CLI (`gh`) auth and config. Treat as a credential store (`chmod 700`). |
| `HOLYGRAVITY_GLAB_CONFIG_DIR` | `./data/glab` | Host directory mounted at `/home/dev/.config/glab-cli`; persisted GitLab CLI (`glab`) auth and config. Treat as a credential store (`chmod 700`). |
| `HOLYGRAVITY_BDATA_CONFIG_DIR` | `./data/bdata` | Host directory mounted at `/home/dev/.config/brightdata-cli`; persisted Bright Data CLI (`bdata`/`brightdata`) credentials and scraper config. Treat as a credential store (`chmod 700`). |
| `HOLYGRAVITY_GIT_CONFIG_DIR` | `./data/git` | Host directory mounted at `/home/dev/.config/git`; the setup scripts copy the host's global Git config here as `config`. |
| `HOLYGRAVITY_DOCKER_SOCKET` | `/var/run/docker.sock` | Host Docker daemon socket mounted into `/var/run/docker.sock` by `docker-compose.full.yaml` (not mounted by `docker-compose.yaml`). Override for rootless Docker or a custom socket path. |

On Linux, the host credential roots (`data/gh`, `data/glab`, `data/bdata`) are
set to `chmod 700`; the `gemini` agent volume is Docker-managed. On Windows,
`setup.ps1` instead grants
`Everyone` full control (inherited) on every bind-mount root: Docker Desktop's
file-sharing backend opens the source in a context that the profile's
user/SYSTEM/Administrators ACEs do not cover, so a narrower ACL makes container
creation fail with `Access is denied`. Keep the checkout under a single-user
profile on a workstation.

### Companion PostgreSQL database

Both Compose files run a companion `postgres` service (official PostgreSQL 19.0)
on the shared `holygravity` user-defined bridge network and pass standard
`PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD`, `PGDATABASE`, and `DATABASE_URL`
connection variables into the `holygravity` container so the bundled PostgreSQL
19 `psql` client and Go, Rust, C/C++, Node, and Python database drivers connect
immediately without extra setup.

| Variable | Default | Meaning / override |
| --- | --- | --- |
| `HOLYGRAVITY_POSTGRES_IMAGE` | `postgres:19.0-trixie` | Official PostgreSQL image tag (Docker Hub `postgres:latest`). PostgreSQL 18+ mounts persistent data at `/var/lib/postgresql` (`PGDATA=/var/lib/postgresql/<major>/docker`). |
| `HOLYGRAVITY_POSTGRES_CONTAINER_NAME` | `${HOLYGRAVITY_CONTAINER_NAME:-holygravity}-postgres` | Companion database container name; derived from `HOLYGRAVITY_CONTAINER_NAME` by default so parallel stacks do not collide. |
| `POSTGRES_USER` | `holygravity` | Initial superuser role created on first cluster initialization (`initdb`). Only takes effect when the persistent volume is empty. |
| `POSTGRES_PASSWORD` | `holygravity-dev` | Initial superuser password set on first `initdb` and exported to `holygravity` via `PGPASSWORD` and `DATABASE_URL`. Replace in `.env` using URL-safe characters (`openssl rand -hex 24`). |
| `POSTGRES_DB` | `holygravity` | Default database created on first `initdb` and exported via `PGDATABASE` and `DATABASE_URL`. |
| `HOLYGRAVITY_POSTGRES_PORT` | `5432` | Host port for the active loopback-only Postgres mapping (`127.0.0.1:${HOLYGRAVITY_POSTGRES_PORT:-5432}:5432`) used by host GUI tools. Inside `holygravity`, always connect to `postgres:5432` or use `DATABASE_URL`. |

### Generated Antigravity PostgreSQL rule

When the companion database is configured, HolyGravity writes
`~/.gemini/config/rules/holygravity-postgresql.md` at startup from the active `PG*`
values (`DATABASE_URL` enables generation when `PGHOST` is unset). The file lives
inside the agent-state mount
(`HOLYGRAVITY_AGENT_DIR`), is marked `<!-- managed-by: holygravity -->`, and is
kept current each start (rewritten only when the values change); a user-authored
file at that path without the marker is preserved. The password is never written:
the rule tells `agy` to read `$PGPASSWORD` or `$DATABASE_URL` instead.

### Generated Antigravity published-ports rule

When `HOLYGRAVITY_PUBLISHED_PORTS` is non-empty, HolyGravity writes
`~/.gemini/config/rules/holygravity-ports.md` at startup listing the published
ports in preference order so `agy` runs web apps and dev servers on
host-reachable ports (and binds `0.0.0.0` inside the container while avoiding
the reserved terminal ports `7681`, `7682`, and `7683`). Entries may be plain
ports (`3000`), `host:container` pairs (`13000:3000`), or `ip:host:container`
triples (`127.0.0.1:3000:3000`), with optional `/tcp` or `/udp` suffixes. The
file is marked `<!-- managed-by: holygravity -->` and updated idempotently on
every start. An unset `HOLYGRAVITY_PUBLISHED_PORTS` (or one absent from `.env`)
resolves to the thirteen-port default and keeps a managed rule. An explicitly
empty value (`HOLYGRAVITY_PUBLISHED_PORTS=`) removes a managed rule; any
user-authored file without the marker is always preserved.

### Generated Antigravity app-deployment rule

At every startup HolyGravity writes
`~/.gemini/config/rules/holygravity-app-deployment.md` (inside the agent-state
mount, `HOLYGRAVITY_AGENT_DIR`). The rule is static and takes no environment
input. It requires every app `agy` creates to deploy with Docker Compose (a
`docker-compose.yml` at the app root), ship `run.sh` and `run.ps1` supporting
`start`, `stop`, `restart`, and `list` (with `start` and `list` printing every
access URL/port), and use PostgreSQL for persistence rather than SQLite, an
in-memory store, or JSON files. It points at the reference implementations at
`/usr/local/share/holygravity/templates/run.sh` and
`/usr/local/share/holygravity/templates/run.ps1`.

The file is marked `<!-- managed-by: holygravity -->`, rewritten only when its
content changes (idempotent), and preserves a user-authored file without the
marker, as well as a symlink or directory at that path. When the destination is
unusable the entrypoint logs a warning and startup continues.

### Optional automation authentication

Browser OAuth through `/agy` is the default and needs none of these. Uncomment
exactly one automation mode (see
[antigravity-auth.md](antigravity-auth.md)). Never commit real secrets.

| Variable | Default | Meaning / override |
| --- | --- | --- |
| `GEMINI_API_KEY` | unset | Gemini API key. Also set the provider to `"gemini"` in `~/.gemini/antigravity-cli/settings.json`. Do not bake it into the image. |
| `AGY_ADC_AUTH` | unset | Set to `true` to use Application Default Credentials instead of interactive OAuth. |
| `GOOGLE_APPLICATION_CREDENTIALS` | unset | Path to a service-account file for ADC, for example `/run/secrets/gcp.json`. Mount the file read-only into the container. |

## Published ports

The terminal, the thirteen dev-server ports, the web port, SSH, and the Postgres
host port are published by default. Every mapping binds `127.0.0.1`; widen one
only behind TLS and authentication.

| Mapping | Purpose |
| --- | --- |
| `127.0.0.1:${HOLYGRAVITY_TERMINAL_PORT:-7681}:7681` | Authenticated terminal router. `/shell` and `/agy` share this port; `/` redirects to the shell after login. |
| `127.0.0.1:3000:3000` | Active default: Next.js, Express, or a generic Node dev server. |
| `127.0.0.1:5173:5173` | Active default: Vite dev server. |
| `127.0.0.1:5174:5174` | Active default: Vite dev server (second instance). |
| `127.0.0.1:5175:5175` | Active default: Vite dev server (third instance). |
| `127.0.0.1:4321:4321` | Active default: Astro dev server. |
| `127.0.0.1:4322:4322` | Active default: Astro dev server (second instance). |
| `127.0.0.1:4323:4323` | Active default: Astro dev server (third instance). |
| `127.0.0.1:4173:4173` | Active default: Vite preview server. |
| `127.0.0.1:4174:4174` | Active default: Vite preview server (second instance). |
| `127.0.0.1:4175:4175` | Active default: Vite preview server (third instance). |
| `127.0.0.1:8000:8000` | Active default: Django, Flask, `python3 -m http.server`, or `http-server`. |
| `127.0.0.1:8001:8001` | Active default: generic HTTP server (second instance). |
| `127.0.0.1:8002:8002` | Active default: generic HTTP server (third instance). |
| `127.0.0.1:${HOLYGRAVITY_WEB_PORT:-8080}:${HOLYGRAVITY_WEB_PORT:-8080}` | Active default: arbitrary app on an overridable port. Both sides use the variable, so the app must listen on `HOLYGRAVITY_WEB_PORT`. |
| `127.0.0.1:2222:22` | Active default: SSH, host port `2222` to container port `22`. |
| `127.0.0.1:${HOLYGRAVITY_POSTGRES_PORT:-5432}:5432` | Active default on `postgres`: loopback-only host access from GUI clients. Inside the bridge network, applications use `postgres:5432`. |

The dev-server mappings and the web and Postgres host ports are active by
default, so a server started in the container on one of those ports is
immediately reachable from the host on the same port.
`HOLYGRAVITY_PUBLISHED_PORTS` defaults to the same thirteen dev ports and only
needs changing if you alter the mappings.

The two inner ttyd-mobile instances listen on container-loopback `7682` (shell)
and `7683` (`agy`). They are never published to the host; only the router on
`7681` is. The mobile-friendly frontend is served on the same URLs, so a phone
can use `/shell` and `/agy` with the on-screen keyboard and touch selection. On
mouse-driven screens the keyboard starts hidden; the floating ⌨ button toggles
it, each browser remembers its choice, and the `ไทย` / `EN` button switches the
keyboard between the English and Thai Kedmanee layouts.

### SSH server

The image runs OpenSSH `sshd` on container port `22`. Compose publishes it on
loopback host port `2222` (`127.0.0.1:2222:22`), so host clients connect with
`ssh -p 2222 dev@127.0.0.1`; sibling containers on the `holygravity` network use
`ssh dev@holygravity` (port 22). `dev` is the only allowed user, and
`TTYD_PASSWORD` is also set as the `dev` account password for SSH.

## Mounts

The `holygravity` service uses five core host bind mounts in both Compose files
plus the `gemini` Docker named volume for agent state (on startup the entrypoint
chowns only each bind-mount root to `PUID:PGID`; it never recursively rewrites
contents), `docker-compose.full.yaml` additionally mounts
the host Docker daemon socket for Docker-out-of-Docker container creation, and
the companion `postgres` service uses a Docker-managed named volume so database
files stay owned by the container's `postgres` user across Linux, macOS, and
Windows:

| Mapping | Contents and notes |
| --- | --- |
| `${HOLYGRAVITY_WORKSPACE:-./workspace}:/workspace` | Projects and code. The only place user files should live. |
| `${HOLYGRAVITY_AGENT_DIR:-gemini}:/home/dev/.gemini` | OAuth token (`antigravity-cli/antigravity-oauth-token`, mode `0600`), settings, conversation and project state. `gemini` is a Docker named volume by default; a value containing `/` is treated as a host bind-mount path. Survives `down`/`up` and `--force-recreate`. |
| `${HOLYGRAVITY_TERMINAL_STATE:-./data/terminal}:/home/dev/.local/state` | Terminal and tmux state, kept separate so it can be deleted or backed up independently. |
| `${HOLYGRAVITY_GH_CONFIG_DIR:-./data/gh}:/home/dev/.config/gh` | GitHub CLI (`gh`) auth and config. Survives `down`/`up` and `--force-recreate`. |
| `${HOLYGRAVITY_GLAB_CONFIG_DIR:-./data/glab}:/home/dev/.config/glab-cli` | GitLab CLI (`glab`) auth and config. Survives `down`/`up` and `--force-recreate`. |
| `${HOLYGRAVITY_BDATA_CONFIG_DIR:-./data/bdata}:/home/dev/.config/brightdata-cli` | Bright Data CLI (`bdata`/`brightdata`) credentials (`credentials.json`, `scrapers.json`). Survives `down`/`up` and `--force-recreate`. |
| `${HOLYGRAVITY_GIT_CONFIG_DIR:-./data/git}:/home/dev/.config/git` | Host global Git config copied by the setup scripts as `config` (identity, aliases, and settings). Survives `down`/`up` and `--force-recreate`. |
| `${HOLYGRAVITY_DOCKER_SOCKET:-/var/run/docker.sock}:/var/run/docker.sock` | `docker-compose.full.yaml` only. Host Docker daemon socket (Docker-out-of-Docker) so `docker`, `docker compose`, and `docker buildx` inside the container can create sibling containers on the host daemon. The entrypoint adds `dev` to the socket's GID group automatically (on Docker Desktop the socket is `root:root`, so `dev` is added to the container's root group instead). Grants host-root-equivalent control over the Docker daemon; use `docker-compose.yaml` if you do not want Docker socket access. |
| `gemini:/home/dev/.gemini` | Docker named volume for agent state (default; see `HOLYGRAVITY_AGENT_DIR`). |
| `postgres_data:/var/lib/postgresql` | Persistent PostgreSQL 19 data volume (`PGDATA=/var/lib/postgresql/19/docker`, per the official PostgreSQL 18+ Docker Hub layout). Survives `docker compose down`/`up` (removed only with `down -v`). |

Optional ADC adds a read-only file mount, which is commented out in the Compose
files, for example `./secrets/gcp.json:/run/secrets/gcp.json:ro`.

## Fixed container settings

These are part of the shipped contract and are not environment-tunable through
`.env`:

| Setting | Value | Why |
| --- | --- | --- |
| `shm_size` (`holygravity`) | `2g` | Keeps headless Chromium from crashing without `SYS_ADMIN` or a writable `/dev/shm` bind mount. |
| `shm_size` (`postgres`) | `256m` | Recommended by the official PostgreSQL Docker image docs to prevent shared-memory exhaustion during parallel queries. |
| `networks` | `holygravity` (`driver: bridge`) | User-defined bridge network providing internal DNS (`postgres:5432`) while preserving network isolation and loopback-only publishing. Never use `network_mode: host`. |
| `depends_on` | `postgres` (`condition: service_healthy`) | Waits for `pg_isready -h 127.0.0.1` so `holygravity` starts after PostgreSQL finishes `initdb`. |
| `restart` | `unless-stopped` | Recovers after reboots and crashes while respecting an explicit stop. |
| `extra_hosts` | `host.docker.internal:host-gateway` | Lets the container reach host services on Linux; harmless elsewhere. |
| Container terminal port | `7681` | Fixed; only the host side is overridable. |
| Inner ttyd-mobile ports | `7682`, `7683` | Loopback-only backends for `/shell` and `/agy`. |
| Capabilities | none added | No `SYS_ADMIN`, no `SYS_PTRACE`, no `seccomp=unconfined`, no `cap_add`, no `security_opt`, no privileged mode. |

## Release verification variables

These affect `scripts/release-verify.sh` for local verification, not the running
stack or the publish workflow: `HOLYGRAVITY_FORCE_BUILD`, `HOLYGRAVITY_SKIP_BUILD`,
`HOLYGRAVITY_MAX_IMAGE_BYTES`, `HOLYGRAVITY_MAX_BUILD_SECONDS`,
`HOLYGRAVITY_ALLOW_OVER_BUDGET`, `HOLYGRAVITY_EVIDENCE_DIR`, and
`HOLYGRAVITY_CPU_MASK`. See the script header and
[runner-provisioning.md](runner-provisioning.md).
