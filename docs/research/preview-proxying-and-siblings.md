# Sibling-Container Reachability and SPA Subpath Proxying for `/preview/<port>/`

**Ticket:** [#30](https://github.com/utarn/holygravity/issues/30) (Map [#29](https://github.com/utarn/holygravity/issues/29))  
**Scope:** Primary-source technical investigation into (1) how HolyGravity's **terminal router** (`scripts/terminal-router.py`) can reliably detect and reach both in-container listening dev servers and sibling Docker Compose containers, and (2) proven patterns and failure modes for proxying modern dev/prod web apps under `/preview/<port>/` (including `/studio` iframes and WebSocket HMR).

---

## Executive Summary

1. **In-container detection & reachability is fast, reliable, and dependency-free.** Parsing `/proc/net/tcp` and `/proc/net/tcp6` (state `0A` = `TCP_LISTEN`) and mapping socket inodes via `/proc/<pid>/fd` succeeds for every dev server owned by `dev` (the same UID as the terminal router), requires zero subprocesses, and tells the router whether to connect via `127.0.0.1:<port>` or `[::1]:<port>`.
2. **Sibling-container detection works via `aiohttp.UnixConnector("/var/run/docker.sock")`, with zero extra packages.** Because `entrypoint.sh` adds `dev` to the Docker socket's group and `s6-setuidgid dev` loads supplementary groups from `/etc/group`, `terminal-router.py` can query `GET /containers/json` directly over the Unix socket using the already-pinned `aiohttp==3.14.5`.
3. **`host.docker.internal:<PublicPort>` is NOT reliable for loopback-bound sibling containers on native Linux.** On Docker Desktop (macOS/Windows/Linux Desktop), `host.docker.internal` proxies to host `127.0.0.1`. On native Linux Docker Engine, `host.docker.internal:host-gateway` resolves to the bridge gateway IP (e.g., `172.17.0.1`), which receives `ECONNREFUSED` when a sibling publishes `127.0.0.1:<port>:<port>` (and can be dropped by `ufw`/`firewalld` `INPUT` rules even for `0.0.0.0`). Meanwhile, cross-bridge container-to-container traffic is dropped by Docker's `DOCKER-ISOLATION-STAGE-1`/`2` rules.
4. **Never attach `holygravity` to a sibling's `<project>_default` network.** Doing so breaks `./run.sh stop` (`docker compose down` fails with `network ... has active endpoints`) and creates a `127.0.0.11` DNS collision on `postgres` (since `seed-agy-deployment-rule.sh` instructs sibling apps to run their own `postgres` service). The clean cross-platform fix is a **dedicated bridge network** (e.g., `holygravity-preview`, containing no `postgres`/`pgadmin`) or lazily attaching only the target sibling *web* container to it via `POST /networks/{id}/connect`, with a direct `http://127.0.0.1:<port>` link always shown as an escape hatch.
5. **Repo rule tension on published ports:** `holygravity` already binds 13 dev ports (`3000, 5173-5175, 4321-4323, 4173-4175, 8000-8002`, plus `8080`) on host `127.0.0.1`, so sibling Docker Compose containers **cannot** publish those same host ports (`port is already allocated`).
6. **Subpath proxying arbitrary SPAs has hard spec limits—no single zero-config trick handles every framework cleanly:**
   - `<base href="/preview/<port>/">` **does not rewrite root-relative URLs** (`/assets/...`, `/_next/...`, `/@vite/...`) per RFC 3986 §4.2/§5.2.
   - `Referer`-only fallback **cannot route root-relative WebSocket HMR** because the WHATWG WebSockets Living Standard sets `referrer: "no-referrer"` on opening handshakes (browsers omit `Referer` on WebSocket upgrades).
   - Cookie fallback *does* travel on WebSocket handshakes, but suffers from single-origin cross-tab race conditions and router path collisions (e.g., Vite's root `WS /`).
   - Framework-native subpath configs (Vite `base`, Next.js `basePath`, Astro `base`, Django `FORCE_SCRIPT_NAME`) require **unstripped** forwarding (like `ADR-0001` for `/database` and code-server's `/absproxy/<port>/`), whereas unconfigured apps and Flask `ProxyFix(x_prefix=1)` expect **stripped** forwarding (`/proxy/<port>/`).
   - **Recommended layered proxy contract:** Prefix-stripping `/preview/<port>/` with header rewriting (`Location`, `Set-Cookie`, `X-Forwarded-*`, framing headers for `/studio` iframes), **streaming HTTP** (`aiohttp.web.StreamResponse`) instead of full buffering, **stripping HolyGravity's `Authorization: Basic` header** before forwarding upstream, bounded **Referer + WebSocket-aware fallback** for escaped root-relative paths that do not collide with router-owned routes, plus an **always-visible "Open direct (`127.0.0.1:<port>`)"** link for local users and documented opt-in subpath conventions when full single-port remote-tunnel SPA fidelity is required.

---

## 1. HolyGravity Runtime Environment (Repo Primary Sources)

All facts below are verified directly from the repository source files:

- **Terminal router process & UID/GID:**
  - `s6-overlay/s6-rc.d/terminal-router/run` (line 19) launches the router as:
    `exec /command/s6-setuidgid dev python3 /usr/local/bin/terminal-router.py`
  - `scripts/entrypoint.sh` (`prepare_docker_socket()`, lines 96–146) checks `[ -S /var/run/docker.sock ]`, inspects its numeric GID (`stat -c '%g'`), creates/updates a matching group (`docker` on Linux, or `root` gid `0` on Docker Desktop), and runs `usermod -aG "$sock_group" dev`.
  - Per the official `s6-setuidgid` documentation ([skarnet.org: s6-setuidgid](https://skarnet.org/software/s6/s6-setuidgid.html)), `s6-setuidgid <account>` sets real/effective UID and GID **and** initializes supplementary groups from `/etc/group` (equivalent to `initgroups(3)`). Therefore, `terminal-router.py` inherits read/write access to `/var/run/docker.sock` whenever the socket is mounted and the entrypoint started as root.
- **Core stack networking (`docker-compose.yml`):**
  - Services `holygravity`, `postgres`, and `pgadmin` share the user-defined bridge network `holygravity` (`driver: bridge`, lines 63–64, 269–270, 333–334, 390–392).
  - `holygravity` declares `extra_hosts: ["host.docker.internal:host-gateway"]` (lines 70–71).
  - `holygravity` mounts `${HOLYGRAVITY_DOCKER_SOCKET:-/var/run/docker.sock}:/var/run/docker.sock` (line 165), though users may remove it via `compose.override.yml` (lines 17–19, 162–164).
- **Published ports on the host (`docker-compose.yml`, lines 87–115, 279–280):**
  - Every published port binds `127.0.0.1` by default:
    - `holygravity`: `7681` (terminal router), `3000`, `5173–5175`, `4321–4323`, `4173–4175`, `8000–8002`, `${HOLYGRAVITY_WEB_PORT:-8080}`, `2222->22` (SSH).
    - `postgres`: `127.0.0.1:${HOLYGRAVITY_POSTGRES_PORT:-5432}:5432`.
    - `pgadmin`: **no published port** (served strictly via `/database` on the terminal router per `docs/adr/0001-pgadmin-under-database-route.md`).
- **Reserved in-container ports (`scripts/terminal-router.py`, `scripts/seed-agy-ports-rule.sh`, `Dockerfile`):**
  - `7681` (`0.0.0.0`, terminal router), `7682` (`127.0.0.1`, shell `ttyd`), `7683` (`127.0.0.1`, agy `ttyd`), `22` (`0.0.0.0`, `sshd`, root-owned).
- **Installed Python & system tooling (`Dockerfile`, `scripts/install-developer-tools.sh`):**
  - Python `3.14.10`, `aiohttp==3.14.5`, `httpx==0.28.1`, `iproute2` (`ss`, `ip`), `docker` CLI `29.10.1`, `docker compose` `5.8.1`. No `docker` Python SDK is installed, and none is needed because `aiohttp` speaks HTTP over Unix sockets natively.
- **Important rule tension (`scripts/seed-agy-deployment-rule.sh` vs `docker-compose.yml`):**
  - `scripts/seed-agy-deployment-rule.sh` (lines 120–122, 144) tells `agy` to deploy every app with its own `docker-compose.yml` (creating sibling containers on the host daemon, including a per-app `postgres` service) AND says *"use one of the published ports from the HolyGravity ports rule so it is reachable from the host"*.
  - **Conflict:** Those 13 ports (`3000, 5173-5175, 4321-4323, 4173-4175, 8000-8002`) plus `8080` and `5432` are already bound on host `127.0.0.1` by `holygravity` and companion `postgres`. A sibling Compose container attempting to publish `127.0.0.1:3000:3000` fails at `docker compose up` with `Bind for 127.0.0.1:3000 failed: port is already allocated`. Sibling containers MUST pick host ports outside `holygravity`'s published port set (e.g., `3001`, `3002`, `8888`, or ephemeral host ports), whereas **in-container** dev servers bind inside `holygravity`'s network namespace and reuse those 13 published ports directly. Downstream specs should clarify this distinction in `seed-agy-deployment-rule.sh` / `seed-agy-ports-rule.sh`.

---

## 2. Detecting and Reaching In-Container Listening Dev Servers

### 2.1 Detection: `/proc/net/tcp{,6}` vs `ss`

| Aspect | Direct `/proc/net/tcp` + `/proc/net/tcp6` + `/proc/<pid>/fd` | Subprocess `ss -tlnpH` (`iproute2`) |
| --- | --- | --- |
| Primary source | Linux kernel [`proc(5)`](https://man7.org/linux/man-pages/man5/proc.5.html), [`proc_pid_fd(5)`](https://man7.org/linux/man-pages/man5/proc_pid_fd.5.html), `include/net/tcp_states.h` | `iproute2` `ss(8)` (uses netlink `SOCK_DIAG` + `/proc/<pid>/fd`) |
| Runtime cost | Pure file reads in Python (~1–2 ms, zero fork/exec) | Spawns a child process per poll |
| Visibility as `dev` | Reads all listening sockets in container netns; resolves PID/cmdline/cwd for all `dev`-owned processes | Same UID restriction: `ss -p` only resolves PID/process name for `dev`-owned sockets |
| IPv4 + IPv6 | Must parse **both** `/proc/net/tcp` and `/proc/net/tcp6` | Single command covers both (`-4 -6`) |
| Parsing stability | Fixed kernel procfs schema | Text output formatting varies across `iproute2` versions |

**Key `/proc` parsing details (Linux kernel `proc(5)` & `include/net/tcp_states.h`):**
- Column 4 (`st`) equals `0A` (`TCP_LISTEN` = 10 decimal).
- Column 2 (`local_address`) is `<hex_ip>:<hex_port>`. On `linux/amd64` (HolyGravity's sole target arch per `Dockerfile` lines 161–164), the 8-hex-char IPv4 address is a 32-bit little-endian integer (e.g., `0100007F` = `127.0.0.1`, `00000000` = `0.0.0.0`); the 4-hex-char port is big-endian hex (`1435` = `5173`). In `/proc/net/tcp6`, the IP is 32 hex chars (four 32-bit little-endian words; `00000000000000000000000001000000` = `::1`, all zeros = `::`, `0000000000000000FFFF0000...` = IPv4-mapped IPv6).
- Column 10 (`inode`) matches `socket:[<inode>]` symlink targets under `/proc/<pid>/fd/`.
- Per [`proc_pid_fd(5)`](https://man7.org/linux/man-pages/man5/proc_pid_fd.5.html), `readlink(2)` on `/proc/<pid>/fd/*` requires a `PTRACE_MODE_READ_FSCREDS` check. Because `terminal-router.py` runs as `dev` and every user terminal, `tmux`, `agy`, and dev server runs as `dev`, the check **succeeds for all user dev servers** and only returns `EACCES` for `root`-owned processes (`sshd` on port 22, s6 supervisors), which are excluded anyway.
- From the matched `<pid>`, reading `/proc/<pid>/cmdline` and `/proc/<pid>/cwd` (same UID) lets the detector label the app with its command (e.g., `vite`, `next-server`, `uvicorn`, `astro`) and `/workspace/<project>` directory.

### 2.2 Filtering & Reachability Inside `holygravity`

- **Exclude reserved ports:** `{22, 7681, 7682, 7683}` (and ignore non-TCP or non-`0A` sockets).
- **Avoid aggressive HTTP probing on every poll:** Sending `GET /` to arbitrary local TCP listeners (e.g., a local Redis, Postgres, or language-server/debug port like Node's `--inspect` 9229) produces protocol errors or log spam. Prefer process-name/port heuristics (or explicit allow/ignore lists for known non-HTTP tools like `sshd`, `postgres`, `redis-server`, `node --inspect`) and only issue an optional lightweight `HEAD /` probe with a short timeout (~300 ms) when classifying unknown listeners, cached briefly.
- **IPv4 vs IPv6 reachability:** Because `terminal-router.py` shares the container's network namespace, it can reach **any** listening port inside `holygravity`—even servers bound strictly to `127.0.0.1` or `::1`, and even ports not published in `docker-compose.yml`!
  - **Subtle trap:** Modern Node.js/Vite/Next.js servers started with default `localhost` may bind IPv6-only `[::1]:<port>` (with `IPV6_V6ONLY=1`). Hardcoding `http://127.0.0.1:<port>` causes `ECONNREFUSED` for IPv6-only listeners. Because `/proc/net/tcp` and `/proc/net/tcp6` expose the exact bound address family, the router should target `http://127.0.0.1:<port>` when an IPv4 listener (or dual-stack `::` without `v6only`) exists, and `http://[::1]:<port>` when only IPv6 loopback `::1` is listening.

---

## 3. Detecting and Reaching Sibling Docker Compose Containers

### 3.1 Detection via Docker Engine API over `/var/run/docker.sock`

`aiohttp==3.14.5` ships `aiohttp.UnixConnector(path="/var/run/docker.sock")` ([aiohttp v3.14.5 `docs/client_reference.rst`](https://github.com/aio-libs/aiohttp/blob/v3.14.5/docs/client_reference.rst), [`docs/client_advanced.rst`](https://github.com/aio-libs/aiohttp/blob/v3.14.5/docs/client_advanced.rst)):

```python
conn = aiohttp.UnixConnector(path="/var/run/docker.sock")
async with aiohttp.ClientSession(connector=conn) as docker_session:
    async with docker_session.get("http://localhost/containers/json") as resp:
        containers = await resp.json()
```

Per the [Docker Engine API `GET /containers/json` reference](https://docs.docker.com/reference/api/engine/latest/#tag/Container/operation/ContainerList):
- Each running container summary includes:
  - `Id`, `Names`, `Image`, `State`
  - `Labels`: Compose sets `com.docker.compose.project`, `com.docker.compose.service`, and `com.docker.compose.project.working_dir` (which maps directly to `/workspace/<project>` when started from inside `holygravity`).
  - `Ports`: array of `{PrivatePort, PublicPort?, Type, IP?}` objects (note: `PublicPort` and `IP` are omitted for exposed-but-unpublished ports; IPv4 `0.0.0.0` and IPv6 `::` may produce two entries for the same `PublicPort`—deduplicate by `(PublicPort, PrivatePort, Type)`).
  - `NetworkSettings.Networks`: map of `{network_name: {NetworkID, IPAddress, Gateway, ...}}`.
- **Self & core stack exclusion:**
  - Identify `holygravity` itself by matching container `Id` prefix against `/etc/hostname` (Docker sets container hostname to the short ID by default, though `docker-compose.yml` sets `hostname: holygravity`! Therefore, match via `socket.gethostname()` + `com.docker.compose.project` + `com.docker.compose.service == "holygravity"`, or inspect `/proc/self/mountinfo` / `/proc/self/cgroup` for the 64-hex container ID, falling back to `HOLYGRAVITY_CONTAINER_NAME`).
  - Exclude all services sharing `holygravity`'s `com.docker.compose.project` (`holygravity`, `postgres`, `pgadmin`)—`pgadmin` is already served at `/database` and `postgres` is not an HTTP app.
  - Exclude common non-HTTP sibling services (e.g., `postgres`, `redis`, `mysql`, `mariadb`, `mongo`, `rabbitmq`, `minio` API/non-web ports, or PrivatePort in `{5432, 3306, 6379, 27017, 5672}`) unless explicitly selected.
- **Graceful degradation:** If `/var/run/docker.sock` does not exist (removed via `compose.override.yml`) or raises `PermissionError` / `ClientConnectorError`, return an empty sibling list with a non-fatal status flag so in-container detection keeps working.

### 3.2 Reachability Matrix: Linux Docker Engine vs Docker Desktop

This is the single biggest portability trap in Docker-out-of-Docker setups:

| Reachability mechanism | Docker Desktop (macOS / Windows / DD Linux) | Native Linux Docker Engine (`dockerd`) | Works if sibling binds `127.0.0.1` on host? | Works if sibling publishes NO host port? |
| --- | --- | --- | --- | --- |
| **`host.docker.internal:<PublicPort>`** | **Works.** Docker Desktop's VM proxy intercepts `host.docker.internal` and connects to host `127.0.0.1:<PublicPort>` ([Docker Desktop Networking](https://docs.docker.com/desktop/features/networking/#i-want-to-connect-from-a-container-to-a-service-on-the-host)). | **Fails for `127.0.0.1`-bound siblings.** `host-gateway` resolves to the `docker0` bridge IP (e.g., `172.17.0.1`), NOT host `lo` (`127.0.0.1`). Loopback-published ports return `ECONNREFUSED`. Even `0.0.0.0`-bound siblings can be silently dropped by `ufw`/`firewalld` `INPUT` policy ([Docker Engine networking / packet filtering](https://docs.docker.com/engine/network/packet-filtering-firewalls/)). | Docker Desktop: Yes. **Native Linux: NO.** | No |
| **Direct sibling container IP on sibling's own `<app>_default` bridge** | **Fails (isolated).** | **Fails (isolated).** Docker's `DOCKER-ISOLATION-STAGE-1` and `DOCKER-ISOLATION-STAGE-2` iptables/nftables chains drop packets crossing between different user-defined bridge networks ([Docker Bridge Networks](https://docs.docker.com/engine/network/drivers/bridge/), [Packet Filtering & Firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/)). | N/A (blocked across bridges) | N/A (blocked across bridges) |
| **Shared user-defined bridge network (`<sibling_IP>:<PrivatePort>`)** | **Works.** Direct L2/L3 container-to-container routing on the shared bridge. | **Works.** Direct L2/L3 routing on the shared bridge; completely bypasses host `127.0.0.1` binding, `host-gateway`, and host `ufw`/`firewalld` `INPUT` rules. | **Yes (both platforms)** | **Yes (both platforms)** |

### 3.3 Why Attaching `holygravity` to `<app>_default` Is Dangerous (and the Safe Alternative)

If `terminal-router.py` needs to reach a sibling container on native Linux over a shared bridge network, **the direction of `POST /networks/{id}/connect` matters critically**:

- **Anti-pattern — Connecting `holygravity` to `<app>_default`:**
  1. **Breaks `docker compose down` / `./run.sh stop`:** Per [Docker `network rm` / Compose `down` docs](https://docs.docker.com/reference/cli/docker/network/rm/), Docker refuses to delete a network that still has attached containers (`error while removing network: network <app>_default has active endpoints`). Because `holygravity` stays running, every sibling app's `./run.sh stop` will fail until `holygravity` manually disconnects!
  2. **Shadows `postgres` DNS inside `holygravity`:** Per `scripts/seed-agy-deployment-rule.sh` (line 144), sibling Compose apps define their own `postgres` service. Docker's embedded DNS (`127.0.0.11`) resolves container/service names across **all** networks a container is attached to ([Docker Embedded DNS / multi-network docs](https://docs.docker.com/engine/network/drivers/bridge/)). Joining `<app>_default` puts two `postgres` services in `holygravity`'s DNS search scope, risking silent misrouting of `DATABASE_URL=postgresql://...@postgres:5432/...`!
- **Safe pattern — Dedicated `holygravity-preview` bridge network (or attaching ONLY the sibling *web* container):**
  1. Define a dedicated user-defined bridge network (e.g., `holygravity-preview`) attached only to `holygravity` (NOT `postgres` or `pgadmin`)—so `postgres` and `pgadmin` DNS names never leak into or collide with sibling containers.
  2. To reach a sibling web container on native Linux when it is not already on a shared network:
     - **Option A (Declarative / opt-in):** Document/template optional attachment of the app's web service to `holygravity-preview` (`external: true`), or
     - **Option B (Lazy API attach via Docker Engine API [`POST /networks/{id}/connect`](https://docs.docker.com/reference/api/engine/latest/#tag/Network/operation/NetworkConnect)):** When the user opens `/preview/<port>/` for an unreachable sibling container, `terminal-router.py` connects **the sibling web container** (`{"Container": sibling_id, "EndpointConfig": {}}`, with no conflicting aliases) to `holygravity-preview`, then reads its assigned IP via `GET /containers/{id}/json` and proxies to `http://<sibling_preview_ip>:<PrivatePort>`.
     - **Why cleanup stays clean:** When the user runs `./run.sh stop` (`docker compose down`) in the sibling project, Docker stops and removes the sibling container—automatically detaching it from `holygravity-preview`—and deletes `<app>_default` cleanly with **zero** `active endpoints` errors.
     - **Security/scope caveat:** Only ever attach a container that the user explicitly requests to preview (or that carries a published HTTP port), and never attach database containers. Also check `GwPriority` / default route: per [Docker Engine API `EndpointSettings`](https://docs.docker.com/reference/api/engine/latest/#tag/Network/operation/NetworkConnect), attaching a secondary bridge network does not replace the container's existing default gateway if `GwPriority` is left unset/lower, though verifying egress behavior in a smoke test is recommended.

### 3.4 Recommended Sibling Resolution Order

When `/preview/<port>/` receives a request for `<port>`:
1. **In-container listener check first:** If `/proc/net/tcp{,6}` shows a listening socket on `<port>` (not in reserved `{22, 7681, 7682, 7683}`), proxy to `http://127.0.0.1:<port>` (or `http://[::1]:<port>` if IPv6-only).
2. **Sibling container match by `PublicPort == <port>`:**
   - **2a. Shared bridge IP:** If the sibling already shares any bridge network with `holygravity`, proxy to `http://<sibling_ip_on_shared_net>:<PrivatePort>`.
   - **2b. `host.docker.internal:<PublicPort>`:** If no shared network exists, attempt TCP connect (fast timeout ~500 ms) to `http://host.docker.internal:<PublicPort>`. This succeeds immediately on Docker Desktop and on `0.0.0.0`-bound Linux hosts without mutating Docker networks.
   - **2c. Native Linux fallback:** If `host.docker.internal:<PublicPort>` fails (`ECONNREFUSED` or timeout), either lazily attach the sibling web container to `holygravity-preview` via `POST /networks/{id}/connect` (if that policy is approved in the design grilling ticket) and proxy to `<sibling_preview_ip>:<PrivatePort>`, OR return a clear actionable 502/HTML notice with the direct host link `http://127.0.0.1:<PublicPort>`.
3. **Unpublished sibling containers (no `PublicPort`):** Keying `/preview/<port>/` by host-visible port avoids collisions between in-container ports and sibling `PublicPort`s (since host loopback cannot bind the same port twice). If future specs want to preview unpublished sibling containers (where two siblings might both use `PrivatePort: 3000`), use a distinct route namespace such as `/preview/container/<short-id>/<private-port>/` rather than overloading `/preview/<port>/`.

---

## 4. Subpath Proxying Modern Web Apps Under `/preview/<port>/`

### 4.1 Why Arbitrary Subpath Proxying Breaks by Spec

When a browser loads `http://127.0.0.1:7681/preview/5173/`, the origin is `http://127.0.0.1:7681` and the mount prefix is `/preview/5173/`.

1. **Root-relative URLs ignore the subpath (RFC 3986 §4.2, §5.2):**
   - Any URL beginning with a single `/` (`/_next/static/...`, `/@vite/client`, `/src/main.tsx`, `/assets/app.js`, `/api/todos`) is an *absolute-path reference*. Per [RFC 3986 §5.2](https://www.rfc-editor.org/rfc/rfc3986#section-5.2), browsers discard the current document path entirely and resolve it against the origin root (`http://127.0.0.1:7681/...`).
   - **Why `<base href="/preview/5173/">` does NOT solve this:** Per [MDN `<base>` documentation](https://developer.mozilla.org/en-US/docs/Web/HTML/Element/base) and RFC 3986 §5.2, `<base href>` only changes resolution of *relative-path* references (`assets/app.js`, `./logo.png`). Root-relative `/...` URLs still strip `/preview/5173/` and hit the domain root. Worse, injecting `<base>` breaks same-page `#anchor` links on subpaths and SVG `url(#id)` references.
2. **WebSocket upgrades omit `Referer` by spec (WHATWG WebSockets Living Standard):**
   - Per the [WHATWG WebSockets Living Standard](https://websockets.spec.whatwg.org/), the opening handshake constructs a Fetch request with **`referrer: "no-referrer"`**. Browsers send `Origin` (scheme + host + port, **no path**) and `Cookie` (origin-scoped), but **never send `Referer`**.
   - Consequently, any proxy strategy relying solely on `Referer` to rescue root-relative requests **cannot route root-relative WebSocket HMR connections** (`ws://127.0.0.1:7681/` for Vite, `ws://127.0.0.1:7681/_next/webpack-hmr` for Next.js).

### 4.2 Framework-by-Framework Behavior (Primary Documentation & Source)

| Framework | Default (unconfigured) emissions | Native subpath config | Stripped vs Unstripped when configured? | Real proxy gotchas (primary source) |
| --- | --- | --- | --- | --- |
| **Vite 8** (`vite@8.3.5`) | HTML `<script src="/@vite/client">`, `<script src="/src/main.tsx">`; transformed ESM JS `import "/@react-refresh"`, `import "/node_modules/.vite/deps/..."`; CSS `url(/...)`; HMR WS to `ws://<host>/` with `Sec-WebSocket-Protocol: vite-hmr` | `base: '/preview/5173/'` or CLI `vite --base=/preview/5173/` ([Vite `shared-options.md`](https://github.com/vitejs/vite/blob/v8.3.5/docs/config/shared-options.md)) | **Unstripped** (keep `/preview/5173/`) | 1. **`base: './'` does NOT work in dev mode:** [`packages/vite/src/node/config.ts`](https://github.com/vitejs/vite/blob/v8.3.5/packages/vite/src/node/config.ts) ignores `'./'` / `''` when `!isBuild \|\| config.build?.ssr` and forces `'/'`.<br>2. **`server.allowedHosts`** ([`server-options.md`](https://github.com/vitejs/vite/blob/v8.3.5/docs/config/server-options.md)) allows `localhost`, `.localhost`, and IPs by default, but returns `403` over custom tunnel hostnames unless `Host` is rewritten to `127.0.0.1:<port>` or `__VITE_ADDITIONAL_SERVER_ALLOWED_HOSTS` is set.<br>3. If proxied HMR WS fails, Vite falls back to a direct connection to `ws://<host>:<vite_port>/` (works locally if port is published; fails over a single-port tunnel). |
| **Next.js** (14/15/16) | `/_next/static/...`, `/_next/image?...`, `/_next/webpack-hmr` (WS), RSC fetches (`RSC: 1`), client `<Link href="/about">` | `basePath: '/preview/3000'` ([Next.js `basePath.mdx`](https://github.com/vercel/next.js/blob/canary/docs/01-app/03-api-reference/05-config/01-next-config-js/basePath.mdx)) | **Unstripped** (keep `/preview/3000/`) | 1. **`basePath` is build-time only:** Inlined into client bundles; cannot be changed without rebuilding.<br>2. **Server Actions CSRF check** ([`action-handler.ts`](https://github.com/vercel/next.js/blob/canary/packages/next/src/server/app-render/action-handler.ts), [`serverActions.mdx`](https://github.com/vercel/next.js/blob/canary/docs/01-app/03-api-reference/05-config/01-next-config-js/serverActions.mdx)): Compares `Origin` host against **`x-forwarded-host`** (first) or `host` (fallback). If the proxy rewrites `Host` without setting `X-Forwarded-Host: <browser-host>`, every Server Action aborts with `500 Invalid Server Actions request`.<br>3. **`allowedDevOrigins`** ([`allowedDevOrigins.mdx`](https://github.com/vercel/next.js/blob/canary/docs/01-app/03-api-reference/05-config/01-next-config-js/allowedDevOrigins.mdx)) blocks dev assets on non-localhost origins unless configured. |
| **Astro** (v5/v6) | `/@vite/client`, `/_astro/...`, `/src/...`, Vite HMR WS | `base: '/preview/4321'` or CLI `astro dev --base /preview/4321` ([Astro Config Reference](https://github.com/withastro/docs/blob/main/src/content/docs/en/reference/configuration-reference.mdx), [CLI Reference](https://github.com/withastro/docs/blob/main/src/content/docs/en/reference/cli-reference.mdx)) | **Unstripped** (keep `/preview/4321/`) | Uses Vite underneath for dev/HMR; `import.meta.env.BASE_URL` reflects `base` + `trailingSlash`; hardcoded `/...` `<a href>` links still require manual `BASE_URL` prefixing. |
| **Django** (4.x/5.x) | `<link href="/static/...">`, `Location: /admin/login/`, `Set-Cookie: sessionid=...; Path=/`, `X-Frame-Options: DENY` | `FORCE_SCRIPT_NAME = '/preview/8000'`, `USE_X_FORWARDED_HOST = True`, `CSRF_TRUSTED_ORIGINS` ([Django Settings](https://docs.djangoproject.com/en/stable/ref/settings/)) | **Unstripped** (or WSGI `SCRIPT_NAME` header with stripped path) | 1. Django 4.0+ `CsrfViewMiddleware` strictly checks `Origin` against host+scheme on unsafe methods (`POST`/`PUT`/`DELETE`); mismatch produces `403 CSRF verification failed`.<br>2. Default `XFrameOptionsMiddleware` sends `X-Frame-Options: DENY`, which blocks `/studio` iframes unless rewritten by the router. |
| **Flask / Werkzeug** | `<a href="/...">`, `Location: /login`, `Set-Cookie: session=...; Path=/` | `ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)` ([Werkzeug `ProxyFix`](https://werkzeug.palletsprojects.com/en/stable/middleware/proxy_fix/), [Flask Proxy Setup](https://flask.palletsprojects.com/en/stable/deploying/proxy_fix/)) | **Stripped** + `X-Forwarded-Prefix: /preview/8000` | Only `url_for()` respects `SCRIPT_NAME` from `X-Forwarded-Prefix`; hardcoded `/static/...` or `/api/...` strings in templates/JS still escape to root. |

*(Precedent in real developer-environment proxies: both [code-server](https://coder.com/docs/code-server/guide#proxying-to-a-port) and [jupyter-server-proxy](https://jupyter-server-proxy.readthedocs.io/en/latest/server-process.html) had to expose **two** separate routes—`/proxy/<port>/` (stripped) and `/absproxy/<port>/` (unstripped)—precisely because unconfigured apps and `ProxyFix` expect stripped paths while Vite `base`, Next.js `basePath`, Astro `base`, and Gunicorn `SCRIPT_NAME` expect unstripped paths. See also `docs/adr/0001-pgadmin-under-database-route.md` lines 53–56 for the exact Gunicorn `SCRIPT_NAME` precedent in HolyGravity.)*

### 4.3 Strategy Comparison: What Works and What Breaks in Practice

| Strategy | What works | Where it breaks in practice |
| --- | --- | --- |
| **A. Prefix-stripping + header rewriting only** (strip `/preview/<port>`, rewrite `Location` & framing headers, send `X-Forwarded-*`) | Static HTML with relative paths, Vite prod builds with `base: './'`, Flask `ProxyFix(x_prefix=1)`, JSON APIs. | Every unconfigured Vite dev server, Next.js dev/prod app, Astro dev server, and Django/Flask app with `/static/...` or `/api/...`—subresources hit `127.0.0.1:7681/<path>` and `404`. |
| **B. Prefix-stripping + HTML/CSS/JS body rewriting** | Basic SSR HTML apps (Django/Flask/Express) for static `href`/`src`/`action` attributes and CSS `url(/...)`. | 1. **Dynamic JS URLs** (`fetch('/api/...')`, `new WebSocket(...)`, Vite ESM `import()` chunks, `history.pushState('/about')`) cannot be safely regex-rewritten without corrupting JS/JSON.<br>2. **SPA client routers** read `window.location.pathname`, see `/preview/<port>/`, and render the app's own 404 screen.<br>3. **SRI (`integrity="..."`)** breaks if HTML/JS is mutated.<br>4. **Streaming SSR & SSE** break if responses are buffered. |
| **C. `Referer` + Cookie fallback for escaped root-relative paths** | Rescues **unconfigured** Vite, Next.js, Astro, and Django/Flask root-relative assets (`/_next/...`, `/@vite/...`, `/src/...`, `/static/...`, `/api/...`) **without modifying user app configs**. Under browsers' default `Referrer-Policy: strict-origin-when-cross-origin` ([MDN](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy)), same-origin HTTP requests carry the full `Referer: .../preview/<port>/...`. | 1. **`Referer` is NEVER sent on WebSocket upgrades** (WHATWG WebSockets spec sets `referrer: "no-referrer"`), so WS HMR requires cookie fallback.<br>2. **Multi-tab cookie race:** `hg_preview_port` cookie is origin-wide (`127.0.0.1:7681`); opening two previews concurrently overwrites the cookie and misroutes WS/no-referer requests.<br>3. **Router route collisions:** App requests to `/`, `/shell`, `/agy`, `/database`, `/studio`, `/files`, or `/ws` must never hijack HolyGravity's own routes (note: `WS /` with `Sec-WebSocket-Protocol: vite-hmr` can be safely distinguished from `GET /` HTML!).<br>4. **`Referrer-Policy: no-referrer`** sent by the app disables `Referer` fallback unless stripped/downgraded by the router.<br>5. **`history.pushState('/about')`** changes the URL outside `/preview/<port>/`; reloading breaks unless cookie fallback catches non-router paths. |
| **D. App-native subpath (`base` / `basePath` / `SCRIPT_NAME`) + unstripped mode** | Cleanest subpath behavior: full routing, assets, cookies, and HMR with zero heuristics. | Fails the "Newbie Vibe Coder" zero-config bar: `create-next-app` / `create-vite` apps don't set it by default, and Next.js `basePath` is baked into production builds (polluting deployed artifacts if committed). |
| **E. Direct loopback URL (`http://127.0.0.1:<port>`) or `<port>.localhost:7681` subdomain** | **Zero** subpath issues—each port gets its own clean origin (`localStorage`, cookies, root `/`, full HMR). | - Direct `127.0.0.1:<port>` fails over a **single-port remote tunnel** forwarding only `:7681` (SSH/Tailscale/Cloudflare Tunnel).<br>- `<port>.localhost:7681` re-prompts HTTP Basic Auth per port (credentials are origin-scoped), fails on non-localhost IPs/hostnames, and makes `/studio` iframes cross-origin (blocked by `X-Frame-Options: SAMEORIGIN`). |

---

## 5. Required Protocol, Security & `/studio` Iframe Mechanics for `terminal-router.py`

Regardless of which fallback tier is adopted in the downstream spec, `scripts/terminal-router.py` has **seven concrete protocol and security requirements** for `/preview/<port>/`:

### 5.1 CRITICAL Security Fix: Strip HolyGravity's `Authorization: Basic` Header
In the current `scripts/terminal-router.py`, `forward_request_headers()` (lines 140–146) and `forward_websocket_headers()` (lines 184–190) forward the `Authorization` header unchanged to the backend (intentional for `ttyd`, which checks `-c :TTYD_PASSWORD`).  
**For `/preview/<port>/`, forwarding HolyGravity's `Authorization` header is both a credential leak and a functional bug:**
- It leaks `TTYD_PASSWORD` into arbitrary user-written app logs, request dumps, or third-party middleware.
- It breaks user apps that inspect `Authorization` (e.g., FastAPI/Express/Django JWT or Basic Auth middleware sees HolyGravity's `Basic` header and returns `401`/`403`).
- **Fix:** For `/preview/` HTTP and WebSocket requests, strip `Authorization` whenever its decoded Basic credential matches `EXPECTED_CREDENTIALS` (leaving custom `Bearer` tokens sent by the app's own JS intact).

### 5.2 Framing Headers for `/studio` Iframes (`X-Frame-Options` & CSP `frame-ancestors`)
Because `/studio` and `/preview/<port>/` share the same origin (`127.0.0.1:7681`):
- Upstream apps like Django (`XFrameOptionsMiddleware` defaults to `DENY`) or Helmet/Express block iframe rendering with `X-Frame-Options: DENY` or `Content-Security-Policy: frame-ancestors 'none'`.
- Per [MDN `X-Frame-Options`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options) and [MDN CSP `frame-ancestors`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors), **modern browsers ignore `X-Frame-Options` whenever CSP `frame-ancestors` is present**, so the router must handle **both**:
  - Rewrite `X-Frame-Options: DENY` (or strip `X-Frame-Options` entirely) -> `SAMEORIGIN` on `/preview/<port>/` responses.
  - Parse `Content-Security-Policy` (if present) and rewrite `frame-ancestors` from `'none'` (or restrictive origins) to `'self'` (or remove the `frame-ancestors` directive).

### 5.3 Streaming HTTP Responses (`aiohttp.web.StreamResponse`)
`scripts/terminal-router.py` currently buffers the entire upstream body (`payload = await upstream.read()`, line 237). For `/preview/<port>/`, full buffering breaks:
- Server-Sent Events (`Content-Type: text/event-stream`, used by AI streaming UIs and dev hot-reloaders)
- Next.js App Router React Suspense streaming HTML
- Large binary/media downloads (risks OOM)

Per [`aiohttp` v3.14.5 `docs/web_reference.rst` and `docs/streams.rst`](https://github.com/aio-libs/aiohttp/blob/v3.14.5/docs/web_reference.rst), `/preview/<port>/` should stream responses with `web.StreamResponse` + `async for chunk in upstream.content.iter_chunked(65536): await resp.write(chunk)` (calling `await resp.write_eof()` at completion), avoiding full-body buffering entirely unless a bounded non-streaming HTML rewrite is explicitly invoked.

### 5.4 Redirect (`Location`), Trailing Slash, and `Set-Cookie` Rewriting
- **Trailing slash normalization:** Redirect `GET /preview/<port>` (no trailing slash) -> `/preview/<port>/` (preserving query string) so relative URLs resolve inside `/preview/<port>/`.
- **`Location` rewriting** (keep `allow_redirects=False` as in `terminal-router.py` line 229):
  - Root-relative `Location: /login` -> `Location: /preview/<port>/login` (unless it already starts with `/preview/<port>/`).
  - Upstream-origin absolute `Location: http://127.0.0.1:<port>/login` or `http://localhost:<port>/login` -> `/preview/<port>/login`.
  - External URLs (`https://...`) pass through untouched.
- **`Set-Cookie` handling** ([MDN `Set-Cookie`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)):
  - Preserve multiple `Set-Cookie` headers (`CIMultiDict` already supports this).
  - Strip mismatched `Domain=` attributes (e.g., `Domain=localhost` when accessed via `127.0.0.1`).
  - Strip `Secure` only when the client connected to the terminal router over plain `http://` (note: if `SameSite=None` is set without `Secure`, modern browsers reject the cookie per MDN; downgrading `SameSite=None` to `SameSite=Lax` when stripping `Secure` on plain HTTP avoids silent cookie drops).
  - **Subtle `Path` tradeoff:** Rewriting `Path=/` -> `Path=/preview/<port>/` isolates cookies between previewed apps, **but** if an unconfigured app uses Referer/cookie fallback for root-relative `/api/...` calls, scoping the app's session cookie to `Path=/preview/<port>/` prevents the browser from sending the session cookie to `/api/...`! The spec must align `Set-Cookie` `Path` rewriting with whether root-relative `/api/...` fallback is enabled.

### 5.5 Request `Host`, `X-Forwarded-*`, and `Referrer-Policy` Hygiene
- Overwrite (never trust client-supplied) `X-Forwarded-Proto`, `X-Forwarded-For`, `X-Forwarded-Host` (original client `Host` header, e.g., `127.0.0.1:7681` or tunnel host), `X-Forwarded-Port`, and `X-Forwarded-Prefix: /preview/<port>` (mirroring `pgadmin_headers()` in `scripts/terminal-router.py` lines 152–181).
- Rewriting upstream `Host` to `127.0.0.1:<port>` (or `<target_host>:<target_port>`) prevents Vite `server.allowedHosts` `403` errors over remote tunnels, while preserving `X-Forwarded-Host: <client-host>` satisfies Next.js Server Actions' `origin` vs `x-forwarded-host` CSRF check ([`action-handler.ts`](https://github.com/vercel/next.js/blob/canary/packages/next/src/server/app-render/action-handler.ts)) and Django's `USE_X_FORWARDED_HOST = True`.
- If `Referer` fallback is enabled, strip or relax upstream `Referrer-Policy: no-referrer` to `same-origin` on proxied HTML responses so same-origin subresources keep sending `Referer`.

### 5.6 WebSocket Subprotocol Negotiation (`Sec-WebSocket-Protocol`)
- Vite HMR requires `Sec-WebSocket-Protocol: vite-hmr` to be negotiated end-to-end.
- In `scripts/terminal-router.py` line 281–283, `downstream = web.WebSocketResponse(protocols=protocols, ...)` passes all client-offered protocols instead of the single subprotocol negotiated by `upstream`. For preview WebSockets (and cleanly for all WS routes), pass `protocols=(upstream.protocol,) if upstream.protocol else ()` so the downstream handshake echoes the exact protocol accepted by the upstream server per RFC 6455.

### 5.7 SSRF & Loop Prevention
- Validate `<port>` is an integer in `1..65535`.
- Reject reserved core ports `{22, 7681, 7682, 7683}` (and `5432`) with `403`/`404` to prevent self-recursion (`/preview/7681/` looping back into the router) and bypassing router auth/controls on internal `ttyd` ports `7682`/`7683`.
- Only proxy to verified targets discovered by the in-container or sibling detector (or loopback `127.0.0.1`/`[::1]` + explicitly matched sibling container endpoints), never arbitrary user-supplied hostnames or external IPs.

---

## 6. Recommended Architecture for Downstream Design Tickets

For HolyGravity's Newbie Vibe Coder UX milestone (map #29), the primary-source evidence points to a **pragmatic, transparent, layered design** rather than pretending subpath proxying is magic:

1. **Detection (`GET /api/...` Running Apps detector):**
   - Combine in-container `/proc/net/tcp{,6}` + `/proc/<pid>/fd` (zero subprocesses, `dev`-owned process + `/workspace/<project>` tagging, IPv4/IPv6 aware) with sibling container discovery via `aiohttp.UnixConnector("/var/run/docker.sock")` (`GET /containers/json`, Compose labels, excluding the core stack and DB services, graceful degradation if socket is absent).
2. **Sibling Reachability:**
   - Prefer shared bridge IP (`<ip>:<PrivatePort>`), then `host.docker.internal:<PublicPort>` (covers Docker Desktop out of the box with zero mutation).
   - For native Linux + `127.0.0.1`-bound sibling Compose apps, decide in the grilling ticket between (a) adding a dedicated `holygravity-preview` bridge network in `docker-compose.yml` + lazily attaching only the target sibling web container via `POST /networks/{id}/connect` (clean `docker compose down`, zero `postgres` DNS collision), or (b) keeping networks untouched and flagging Linux loopback-only siblings as "Open directly at `http://127.0.0.1:<port>`".
   - Update `seed-agy-deployment-rule.sh` / `seed-agy-ports-rule.sh` to resolve the host-port collision between `holygravity`'s 13 published ports and sibling Compose services.
3. **Subpath Proxying (`/preview/<port>/` + `/studio`):**
   - **Baseline:** Prefix-stripping streaming HTTP + WebSocket proxy with `Location` rewriting, framing-header relaxation (`X-Frame-Options` + CSP `frame-ancestors`), `X-Forwarded-*` hygiene, `Host` normalization, and stripping HolyGravity's `Authorization: Basic` credential.
   - **Zero-config SPA rescue (best-effort, clearly scoped):** For unknown root-relative paths that do not collide with HolyGravity-owned routes (`/`, `/shell`, `/agy`, `/database`, `/studio`, `/files`, `/preview`, `/api/hg/...`), route via **`Referer` (`/preview/<port>/`) first**, falling back to a short-lived **`hg_preview_port` cookie** specifically for WebSocket upgrades (including `WS /` with `Sec-WebSocket-Protocol: vite-hmr`) and missing-Referer subresources—while documenting the multi-tab caveat.
   - **Always provide two first-class escape hatches in the UI:**
     - **"Open in new tab (`http://127.0.0.1:<port>`)"** when accessed locally—gives Vite/Next.js/Astro their own native origin with 100% fidelity.
     - Optional **unstripped/base-path mode** (or documented `base`/`basePath` env hint) if remote single-port tunnel users run multi-tab Next.js/Vite apps that require strict subpath isolation.

---

## Primary Sources Cited

- **HolyGravity repository:** `docker-compose.yml`, `Dockerfile`, `scripts/terminal-router.py`, `scripts/terminal_router_html.py`, `scripts/entrypoint.sh`, `scripts/seed-agy-deployment-rule.sh`, `scripts/seed-agy-ports-rule.sh`, `scripts/install-developer-tools.sh`, `s6-overlay/s6-rc.d/terminal-router/run`, `templates/run.sh`, `docs/adr/0001-pgadmin-under-database-route.md`, `GLOSSARY.md`.
- **s6 / Linux kernel:** [skarnet.org `s6-setuidgid`](https://skarnet.org/software/s6/s6-setuidgid.html); Linux man-pages [`proc(5)`](https://man7.org/linux/man-pages/man5/proc.5.html) and [`proc_pid_fd(5)`](https://man7.org/linux/man-pages/man5/proc_pid_fd.5.html); Linux kernel `include/net/tcp_states.h`.
- **Docker:** [Docker Engine API `GET /containers/json`](https://docs.docker.com/reference/api/engine/latest/#tag/Container/operation/ContainerList); [Docker Engine API `POST /networks/{id}/connect`](https://docs.docker.com/reference/api/engine/latest/#tag/Network/operation/NetworkConnect); [Docker Bridge Network Driver](https://docs.docker.com/engine/network/drivers/bridge/); [Docker Packet Filtering and Firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/); [Docker Desktop Networking (`host.docker.internal`)](https://docs.docker.com/desktop/features/networking/#i-want-to-connect-from-a-container-to-a-service-on-the-host); [Docker `network rm`](https://docs.docker.com/reference/cli/docker/network/rm/).
- **aiohttp 3.14.5:** [`docs/client_reference.rst` (`UnixConnector`)](https://github.com/aio-libs/aiohttp/blob/v3.14.5/docs/client_reference.rst); [`docs/client_advanced.rst`](https://github.com/aio-libs/aiohttp/blob/v3.14.5/docs/client_advanced.rst); [`docs/web_reference.rst` (`StreamResponse`)](https://github.com/aio-libs/aiohttp/blob/v3.14.5/docs/web_reference.rst); [`docs/streams.rst` (`iter_chunked`)](https://github.com/aio-libs/aiohttp/blob/v3.14.5/docs/streams.rst).
- **Web Standards & MDN:** [RFC 3986 §4.2 & §5.2 (URI Reference Resolution)](https://www.rfc-editor.org/rfc/rfc3986#section-5.2); [WHATWG WebSockets Living Standard](https://websockets.spec.whatwg.org/); [MDN `<base>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Element/base); [MDN `X-Frame-Options`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options); [MDN CSP `frame-ancestors`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors); [MDN `Set-Cookie`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie); [MDN `Referrer-Policy`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy).
- **Frameworks & Prior Art:** [Vite v8.3.5 `shared-options.md`](https://github.com/vitejs/vite/blob/v8.3.5/docs/config/shared-options.md), [`server-options.md`](https://github.com/vitejs/vite/blob/v8.3.5/docs/config/server-options.md), [`guide/build.md`](https://github.com/vitejs/vite/blob/v8.3.5/docs/guide/build.md), and [`packages/vite/src/node/config.ts`](https://github.com/vitejs/vite/blob/v8.3.5/packages/vite/src/node/config.ts); [Next.js `basePath.mdx`](https://github.com/vercel/next.js/blob/canary/docs/01-app/03-api-reference/05-config/01-next-config-js/basePath.mdx), [`assetPrefix.mdx`](https://github.com/vercel/next.js/blob/canary/docs/01-app/03-api-reference/05-config/01-next-config-js/assetPrefix.mdx), [`allowedDevOrigins.mdx`](https://github.com/vercel/next.js/blob/canary/docs/01-app/03-api-reference/05-config/01-next-config-js/allowedDevOrigins.mdx), [`serverActions.mdx`](https://github.com/vercel/next.js/blob/canary/docs/01-app/03-api-reference/05-config/01-next-config-js/serverActions.mdx), and [`action-handler.ts`](https://github.com/vercel/next.js/blob/canary/packages/next/src/server/app-render/action-handler.ts); [Astro Configuration Reference](https://github.com/withastro/docs/blob/main/src/content/docs/en/reference/configuration-reference.mdx) and [CLI Reference](https://github.com/withastro/docs/blob/main/src/content/docs/en/reference/cli-reference.mdx); [Django Settings (`FORCE_SCRIPT_NAME`, `USE_X_FORWARDED_HOST`, `CSRF_TRUSTED_ORIGINS`)](https://docs.djangoproject.com/en/stable/ref/settings/); [Werkzeug `ProxyFix`](https://werkzeug.palletsprojects.com/en/stable/middleware/proxy_fix/) & [Flask Proxy Setup](https://flask.palletsprojects.com/en/stable/deploying/proxy_fix/); [code-server Port Proxying](https://coder.com/docs/code-server/guide#proxying-to-a-port); [jupyter-server-proxy](https://jupyter-server-proxy.readthedocs.io/en/latest/server-process.html).
