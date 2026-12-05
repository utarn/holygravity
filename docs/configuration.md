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
| `TTYD_PASSWORD` | none (required) | HTTP Basic auth password for every terminal path. There is no default and no password ships with the image; Compose refuses to start when it is unset. Set a long random value, e.g. `openssl rand -base64 24`. |
| `PUID` | `1000` | Host UID mapped onto the container `dev` user for bind-mount ownership. On Linux set it to `id -u`. `0` is rejected and replaced with `1000`. |
| `PGID` | `1000` | Host GID mapped onto `dev`. On Linux set it to `id -g`. `0` is rejected and replaced with `1000`. |
| `TZ` | `UTC` | Container timezone (for example `America/New_York`). |
| `NODE_OPTIONS` | empty | Node.js runtime options, e.g. `--max-old-space-size=4096`. |
| `AGY_CLI_DISABLE_AUTO_UPDATE` | `true` | Set by both Compose files; keeps the pinned `agy` binary from self-updating at runtime. Leave it at `true` unless you deliberately want an unpinned CLI. |

### Terminal routing and images

| Variable | Default | Meaning / override |
| --- | --- | --- |
| `HOLYGRAVITY_TERMINAL_PORT` | `7681` | Host port for the browser terminal. The container side is fixed at `7681`. Published on `127.0.0.1` only. |
| `HOLYGRAVITY_WEB_PORT` | `8080` | Host and container port used by the overridable web-app mapping in the commented dev-port template. It only takes effect after you uncomment that mapping, and the app inside the container must listen on the same port. Loopback-bound like every other port. |
| `HOLYGRAVITY_IMAGE` | `holygravity:local` | Image tag Compose runs. Override to pin a published tag or an image built elsewhere. |
| `HOLYGRAVITY_CONTAINER_NAME` | `holygravity` | Container name. Override when running a second instance beside the normal stack. |

### Bind-mount roots

| Variable | Default | Meaning / override |
| --- | --- | --- |
| `HOLYGRAVITY_WORKSPACE` | `./workspace` | Host directory mounted at `/workspace`; your projects and the container working directory. Absolute or relative. |
| `HOLYGRAVITY_AGENT_DIR` | `./data/agent` | Host directory mounted at `/home/dev/.gemini`; OAuth token, CLI settings, and agent state. Treat it as a credential store (`chmod 700`). |
| `HOLYGRAVITY_TERMINAL_STATE` | `./data/terminal` | Host directory mounted at `/home/dev/.local/state`; terminal/tmux state kept separate from agent state. |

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

The only default published mapping is the terminal. Every mapping binds
`127.0.0.1`; widen one only behind TLS and authentication.

| Mapping | Purpose |
| --- | --- |
| `127.0.0.1:${HOLYGRAVITY_TERMINAL_PORT:-7681}:7681` | Authenticated terminal router. `/shell` and `/agy` share this port; `/` redirects to the shell after login. |
| `127.0.0.1:3000:3000` | Commented template: Next.js, Express, or a generic Node dev server. |
| `127.0.0.1:5173:5173` | Commented template: Vite dev server. |
| `127.0.0.1:4321:4321` | Commented template: Astro dev server. |
| `127.0.0.1:4173:4173` | Commented template: Vite preview server. |
| `127.0.0.1:8000:8000` | Commented template: Django, Flask, `python3 -m http.server`, or `http-server`. |
| `127.0.0.1:${HOLYGRAVITY_WEB_PORT:-8080}:${HOLYGRAVITY_WEB_PORT:-8080}` | Commented template: arbitrary app on an overridable port. Both sides use the variable, so the app must listen on `HOLYGRAVITY_WEB_PORT`. |

The two inner ttyd instances listen on container-loopback `7682` (shell) and
`7683` (`agy`). They are never published to the host; only the router on `7681`
is.

## Mounts

All three are bind mounts. On startup the entrypoint chowns only each mount root
to `PUID:PGID`; it never recursively rewrites contents.

| Mapping | Contents and notes |
| --- | --- |
| `${HOLYGRAVITY_WORKSPACE:-./workspace}:/workspace` | Projects and code. The only place user files should live. |
| `${HOLYGRAVITY_AGENT_DIR:-./data/agent}:/home/dev/.gemini` | OAuth token (`antigravity-cli/antigravity-oauth-token`, mode `0600`), settings, conversation and project state. Survives `down`/`up` and `--force-recreate`. |
| `${HOLYGRAVITY_TERMINAL_STATE:-./data/terminal}:/home/dev/.local/state` | Terminal and tmux state, kept separate so it can be deleted or backed up independently. |

Optional ADC adds a read-only file mount, which is commented out in the Compose
files, for example `./secrets/gcp.json:/run/secrets/gcp.json:ro`.

## Fixed container settings

These are part of the shipped contract and are not environment-tunable through
`.env`:

| Setting | Value | Why |
| --- | --- | --- |
| `shm_size` | `2g` | Keeps headless Chromium from crashing without `SYS_ADMIN` or a writable `/dev/shm` bind mount. |
| `network_mode` | `bridge` | Preserves network isolation and loopback-only publishing. Never use `host`. |
| `restart` | `unless-stopped` | Recovers after reboots and crashes while respecting an explicit stop. |
| `extra_hosts` | `host.docker.internal:host-gateway` | Lets the container reach host services on Linux; harmless elsewhere. |
| Container terminal port | `7681` | Fixed; only the host side is overridable. |
| Inner ttyd ports | `7682`, `7683` | Loopback-only backends for `/shell` and `/agy`. |
| Capabilities | none added | No `SYS_ADMIN`, no `SYS_PTRACE`, no `seccomp=unconfined`, no `cap_add`, no `security_opt`, no privileged mode. |

## Release verification variables

These affect `scripts/release-verify.sh` and the publish workflow, not the running
stack: `HOLYGRAVITY_FORCE_BUILD`, `HOLYGRAVITY_SKIP_BUILD`,
`HOLYGRAVITY_MAX_IMAGE_BYTES`, `HOLYGRAVITY_MAX_BUILD_SECONDS`,
`HOLYGRAVITY_ALLOW_OVER_BUDGET`, `HOLYGRAVITY_EVIDENCE_DIR`, and
`HOLYGRAVITY_CPU_MASK`. See the script header and
[runner-provisioning.md](runner-provisioning.md).
