# Research: Read-Only Local Probes for the First-Run Status Checklist

- **Ticket**: `utarn/holygravity#32` (part of map `#29`)
- **Target runtime**: `scripts/terminal-router.py` (Python 3.14.10, `aiohttp==3.14.5`, `pyyaml==6.0.3`, `postgresql-client-19`, `git`, running under `s6-setuidgid dev` with `HOME=/home/dev` and `cwd=/workspace`)
- **Date**: 2026-12-07

## Executive Summary

The **terminal router** (`scripts/terminal-router.py`) can probe all five First-Run Status Checklist items concurrently in **~15–25 ms total** (or **<5 ms** if using the zero-subprocess PostgreSQL wire probe), strictly read-only, with **zero external network calls**, **zero risk of triggering the `agy` concurrent-token race**, and **zero secret exposure**.

| Checklist Item | Recommended Probe | Subprocess? | Expected Latency | Timeout Budget | Never Do |
| --- | --- | --- | --- | --- | --- |
| 1. `agy` auth | Pure-Python env + JSON file inspection (`settings.json`, ADC files, `antigravity-oauth-token`) | No | < 1 ms | N/A (local I/O) | Spawning `agy` (triggers concurrent-token race) |
| 2. GitHub CLI (`gh`) auth | Pure-Python env (`GH_TOKEN`/`GITHUB_TOKEN`) + `yaml.safe_load()` on `hosts.yml` | No | < 1 ms | N/A (local I/O) | `gh auth status` (live HTTPS calls; mutates/deletes refreshable tokens unless `--no-refresh`) |
| 3. Companion PostgreSQL | `pg_isready -q -t 1` via `asyncio.create_subprocess_exec` (env-only params, no password in `argv`); optional zero-subprocess fallback: async TCP + 8-byte `SSLRequest` | Yes (`pg_isready`) or No (`SSLRequest`) | ~10–25 ms (`pg_isready`) / < 1 ms (`SSLRequest`) | 2.0 s (`pg_isready`) / 1.0 s (TCP) | `psql -c 'select 1'` on every `/` hit, or passing `$DATABASE_URL` with password in `argv` |
| 4. Git identity | `git config --show-scope --show-origin --null --get-regexp '^user\.(name\|email)$'` with `cwd="/"` + env fallback + placeholder check | Yes (`git`) | ~4–14 ms | 1.0 s | Reading only `~/.config/git/config` or passing `--global` (misses XDG when `~/.gitconfig` exists) |
| 5. Docker daemon socket | `stat()`/`os.access()` pre-flight + `GET http://localhost/_ping` over `aiohttp.UnixConnector(path, force_close=True)` | No | ~1 ms | 1.5 s | Spawning `docker info` / `docker version` |

---

## Runtime Context & Available Dependencies

The **terminal router** is launched by s6-overlay (`s6-overlay/s6-rc.d/terminal-router/run:15-19`):

- **User**: `dev` (remapped to `PUID:PGID`, plus added to the host Docker socket GID group by `scripts/entrypoint.sh:96-146`).
- **Environment**: `HOME=/home/dev`, `PYTHONUNBUFFERED=1`, `TTYD_PASSWORD`, `PGHOST`/`PGPORT`/`PGUSER`/`PGPASSWORD`/`PGDATABASE`/`DATABASE_URL`, and any optional `GEMINI_API_KEY`, `AGY_ADC_AUTH`, `GOOGLE_APPLICATION_CREDENTIALS`, `GH_TOKEN`/`GITHUB_TOKEN`, or `DOCKER_HOST` passed via Compose (`docker-compose.yml:173-227`).
- **Working directory**: `/workspace` (`s6-overlay/s6-rc.d/terminal-router/run:17`).
- **Installed runtime tools & Python libraries** (`Dockerfile:230-247`, `scripts/install-developer-tools.sh:76,275-287`):
  - Python `3.14.10`, `aiohttp==3.14.5`, `pyyaml==6.0.3` (note: no `psycopg` or `asyncpg` is installed in the base image).
  - `postgresql-client-19` (`pg_isready`, `psql`), `git`, `gh` (`2.106.1`).

---

## Probe 1: Antigravity CLI (`agy`) Authentication State

### Hard Constraint: Never Spawn `agy`

`docs/antigravity-auth.md:29-30,154-168` and `s6-overlay/s6-rc.d/terminal-agy/run:29-30` document a known upstream race: concurrent `agy` processes sharing the same agent home can overwrite `~/.gemini/antigravity-cli/antigravity-oauth-token` with `{"token": null}`. HolyGravity deliberately runs a single persistent `tmux` session (`agy`) behind `/agy`. Therefore, **the terminal router must never spawn `agy`** (not even read-only subcommands) to check login status.

Because HolyGravity has no D-Bus session bus / Desktop Secret Service (`docs/antigravity-auth.md:96-98`), file-based storage under `/home/dev/.gemini/antigravity-cli/` is authoritative.

### Supported Auth Modes and Primary-Source Rules

`agy` supports three authentication modes (`docs/antigravity-auth.md:74-153`, official Antigravity CLI docs at `https://antigravity.google/docs/install.md`, `https://antigravity.google/docs/cli/reference.md`, and `https://antigravity.google/docs/enterprise.md`):

#### Mode A: Gemini API Key (`modelProvider: "gemini"` + `GEMINI_API_KEY`)

Per the official Antigravity CLI documentation (`https://antigravity.google/docs/install.md` — *Using a Gemini API key* & *Troubleshooting API key authentication*; `https://antigravity.google/docs/cli/reference.md` — `settings.json`):

1. `~/.gemini/antigravity-cli/settings.json` must contain `"modelProvider": "gemini"` (`"gemini"` is the only accepted value).
2. `GEMINI_API_KEY` must be non-empty in the process environment (`GOOGLE_API_KEY` and `.env` files are ignored by `agy`).
3. **Critical interaction**:
   - Setting `GEMINI_API_KEY` **without** `"modelProvider": "gemini"` has **no effect** (`agy` still expects OAuth/ADC).
   - Setting `"modelProvider": "gemini"` **without** `GEMINI_API_KEY` causes `agy` to **exit with an error at startup**.

A probe that checks only `os.environ.get("GEMINI_API_KEY")` produces false positives. Both conditions must be evaluated together:

- `modelProvider == "gemini"` AND non-empty `GEMINI_API_KEY` → `status: "ok"`, `mode: "gemini_api_key"`.
- `modelProvider == "gemini"` AND empty/unset `GEMINI_API_KEY` → `status: "misconfigured"`, `mode: "gemini_api_key"`, `detail_code: "missing_gemini_api_key"`.
- `modelProvider != "gemini"` AND non-empty `GEMINI_API_KEY` → do **not** report API-key auth as active; fall through to ADC/OAuth checks (optionally attach an advisory `detail_code: "gemini_api_key_ignored_without_provider"` if OAuth is also missing).

#### Mode B: Application Default Credentials (ADC)

Per the official Antigravity CLI and Enterprise docs (`https://antigravity.google/docs/install.md` — *Application Default Credentials (ADC)*; `https://antigravity.google/docs/enterprise.md` — *ADC (Headless)*) and Google Cloud ADC docs (`https://cloud.google.com/docs/authentication/application-default-credentials`):

1. CLI ADC mode is enabled by `AGY_ADC_AUTH=true` in the environment. (Note: `userSettings.enableAdc` in `~/.gemini/config/config.json` is documented for Antigravity App and IDE, whereas CLI explicitly uses `AGY_ADC_AUTH=true`.)
2. When `os.environ.get("AGY_ADC_AUTH", "").strip().lower() == "true"`, ADC resolves credentials in the standard Google search order:
   1. Path in `GOOGLE_APPLICATION_CREDENTIALS` (if env var is set and non-empty).
   2. Well-known user ADC file: `$HOME/.config/gcloud/application_default_credentials.json` (or `$CLOUDSDK_CONFIG/application_default_credentials.json` if `CLOUDSDK_CONFIG` is set).
   3. Attached GCP metadata server (not applicable to local Docker hosts; should not be probed over HTTP from `/`).
3. Validate the selected file locally (read-only): exists, regular readable file, valid JSON object containing a non-empty string `"type"` (e.g., `"service_account"`, `"authorized_user"`, `"external_account"`, `"impersonated_service_account"`).
   - Valid file found → `status: "ok"`, `mode: "adc"`.
   - `AGY_ADC_AUTH=true` but `GOOGLE_APPLICATION_CREDENTIALS` points to a missing/unreadable/invalid file, or neither path exists → `status: "misconfigured"`, `mode: "adc"`, `detail_code: "adc_credentials_missing_or_invalid"`.

#### Mode C: Interactive Google OAuth / Google Cloud SSO Token File (Default)

- **Authoritative path**: `/home/dev/.gemini/antigravity-cli/antigravity-oauth-token` (`docs/antigravity-auth.md:78`, `tests/agy_session_smoke.sh:58`). Expected POSIX mode: `0600` (`docs/antigravity-auth.md:78,92`).
- **Verified JSON schema** (inspected directly against a live `agy` token file; values redacted to types only):

```json
{
  "token": {
    "access_token": "<string>",
    "token_type": "<string>",
    "refresh_token": "<string>",
    "expiry": "<RFC3339Nano ISO-8601 timestamp string>",
    "expires_in": 3599
  },
  "auth_method": "<string>",
  "id_token_email": "<string>"
}
```

- **State classification**:
  1. File does not exist → `status: "unconfigured"`, `mode: "oauth"`, `detail_code: "token_missing"`.
  2. File unreadable (`PermissionError`/`OSError`) or invalid JSON or non-dict root → `status: "corrupted"`, `mode: "oauth"`, `detail_code: "token_unreadable_or_invalid"`.
  3. `data.get("token")` is `None` or not a `dict` (matches the exact `{"token": null}` concurrent-token race artifact documented in `docs/antigravity-auth.md:157`) → `status: "corrupted"`, `mode: "oauth"`, `detail_code: "token_null_race"`.
  4. `token` dict has a non-empty `refresh_token` → `status: "ok"`, `mode: "oauth"`.
     - **Important**: OAuth2 access tokens are short-lived (~1 hour). An `expiry` timestamp in the past is **normal** when a `refresh_token` is present because `agy` silently refreshes on the next request. Do **not** flag an expired `expiry` as broken when `refresh_token` is non-empty.
  5. `token` dict has a non-empty `access_token` and **no** `refresh_token`:
     - Parse `expiry` with `datetime.fromisoformat(expiry)` (verified on Python 3.14: natively parses RFC3339Nano strings including 9-digit fractional seconds and both `Z` and `+HH:MM` offsets).
     - If `expiry > datetime.now(timezone.utc)` (or `expiry` is absent) → `status: "ok"`, `mode: "oauth"`.
     - If `expiry <= datetime.now(timezone.utc)` → `status: "expired"`, `mode: "oauth"`, `detail_code: "access_token_expired_no_refresh"`.
  6. Neither `access_token` nor `refresh_token` is non-empty → `status: "corrupted"`, `mode: "oauth"`, `detail_code: "token_empty"`.
  7. **Permissions advisory**: Check `stat.S_IMODE(st.st_mode) & 0o077 != 0` to optionally attach a non-blocking warning (`permissions_too_open`), since `agy` expects `0600`.

### Secret Hygiene

Never read into logs or return in HTTP JSON: `access_token`, `refresh_token`, `GEMINI_API_KEY`, or ADC `private_key`/`client_secret`/`refresh_token`. Only emit `status`, `mode`, `detail_code`, and (optionally, behind Basic Auth) non-secret identity metadata such as `auth_method`.

---

## Probe 2: GitHub CLI (`gh`) Authentication State

### Why `gh auth status` Must NOT Be Used

Direct inspection of `gh help auth status` (local `gh 2.103.3`; container pins `2.106.1` in `Dockerfile:191`) and upstream `cli/cli` source (`pkg/cmd/auth/status/status.go:226-232,321-335,459-519`, `internal/config/refreshable.go:42-90`) shows two disqualifying properties:

1. **Always performs live HTTPS network calls**: `buildEntry()` calls `api.CurrentLoginName()` (for env-var tokens) and `shared.GetScopes()` against `api.github.com` for every configured account/host. There is **no `--offline` flag**. On slow or offline networks this blocks `/`, risks API rate-limit errors, and adds 200 ms–seconds of latency.
2. **Not read-only by default**: `gh help auth status` explicitly documents: *"Any expired or near-expiry token that supports refreshing is refreshed automatically, unless `--no-refresh` is given."* In `pkg/cmd/auth/status/status.go:479-486`, a rejected refresh token causes `gh auth status` to acquire `refresh.lock` and **delete the stored credential**.

### Exact Precedence & `hosts.yml` Schema (Primary Source)

From `gh help environment`, `cli/go-gh` (`pkg/auth/auth.go:53-97`), and `cli/cli` (`internal/config/config.go:25-47,340-369`; `internal/config/refreshable.go:20-23`):

1. **Environment variables (checked first; override `hosts.yml`)**:
   - For `github.com`, `*.ghe.com` tenancy hosts, and `github.localhost`: `GH_TOKEN`, then `GITHUB_TOKEN`.
   - For GitHub Enterprise Server hosts (e.g., when `GH_HOST` is set to another hostname): `GH_ENTERPRISE_TOKEN`, then `GITHUB_ENTERPRISE_TOKEN`.
   - If the applicable env var is non-empty → `status: "ok"`, `source: "env:<VAR_NAME>"` (never expose the value).
2. **Configuration directory resolution**:
   - `GH_CONFIG_DIR` if set, else `$XDG_CONFIG_HOME/gh` if set, else `$HOME/.config/gh` (`/home/dev/.config/gh`, bind-mounted from `./data/gh` in `docker-compose.yml:140`).
3. **`hosts.yml` structure** (parsed safely with `yaml.safe_load()` using the image's `pyyaml==6.0.3`):
   - **Multi-account layout (`gh` v2.40+, including pinned v2.106.1)**:
     ```yaml
     github.com:
       user: active-username
       git_protocol: https
       oauth_token: <plaintext token mirrored for active user in headless containers>
       users:
         active-username:
           oauth_token: <plaintext token> # or refreshable_oauth_token
     ```
   - **Legacy single-account layout**:
     ```yaml
     github.com:
       user: username
       oauth_token: <plaintext token>
       git_protocol: https
     ```
   - **Refreshable OAuth credentials (`gh` v2.106+)**: `cli/cli` `internal/config/refreshable.go:23` stores expiring credentials under the separate key `refreshable_oauth_token` (rather than `oauth_token`) at the host or per-user level.
   - **Keyring-only host configs**: On macOS/desktop Linux, `gh auth login` stores tokens in the OS keyring and omits `oauth_token` from `hosts.yml`. Inside HolyGravity (no D-Bus/keyring), `gh auth login` falls back to plaintext storage in `hosts.yml`. However, if a user copies a desktop `hosts.yml` into `./data/gh`, the file will contain `user` / `users` **without** `oauth_token` or `refreshable_oauth_token`.

### Recommended Pure-Python Probe Logic

1. Check `GH_TOKEN` / `GITHUB_TOKEN` (and `GH_ENTERPRISE_TOKEN` / `GITHUB_ENTERPRISE_TOKEN` if `GH_HOST` is non-standard or those vars are set) → if non-empty, return `status: "ok"`, `source: "env"`, `hosts: [GH_HOST or "github.com"]`.
2. Locate `<config_dir>/hosts.yml`:
   - Missing or empty file → `status: "unconfigured"`, `detail_code: "hosts_yml_missing"`.
   - Unreadable or invalid YAML or non-dict root → `status: "corrupted"`, `detail_code: "hosts_yml_invalid"`.
3. Inspect each host entry (preferring `GH_HOST` if set, else `github.com`, else any host present):
   - A host has a **local token** if any of the following is non-empty:
     - `entry.get("oauth_token")` or `entry.get("refreshable_oauth_token")`
     - Active user record `entry["users"][active_user]` has non-empty `oauth_token` or `refreshable_oauth_token`
     - Any user record in `entry["users"]` has non-empty `oauth_token` or `refreshable_oauth_token`
   - If at least one host has a local token → `status: "ok"`, `source: "hosts.yml"`, `hosts: [...]`, `user: <active_user or None>`.
   - If a host entry exists with `user` or `users` but **no** token field → `status: "warning"`, `detail_code: "keyring_token_unavailable"` (explains that credentials appear to live in a host keyring unreachable inside the container; run `gh auth login` in `/shell`).
   - Otherwise → `status: "unconfigured"`.

### Trade-Off & Secret Hygiene

- **Trade-off**: Pure local inspection cannot detect tokens revoked server-side on GitHub.com. This is the intended trade-off for a fast, offline-safe `/` checklist. (An optional, user-triggered "Verify with GitHub" button could run `gh auth status --no-refresh --active` on demand, never automatically on `/`.)
- **Secret hygiene**: Never emit `oauth_token`, `refreshable_oauth_token`, or env token values. Emit only `status`, `source`, `hosts`, `user`, and `detail_code`.

---

## Probe 3: Companion PostgreSQL Health

### Environment Contract & Secret Safety

`docker-compose.yml:207-212` exports `PGHOST=postgres`, `PGPORT=5432`, `PGUSER`, `PGPASSWORD`, `PGDATABASE`, and `DATABASE_URL` into `holygravity`, and `depends_on: postgres: condition: service_healthy` (`docker-compose.yml:75-77`) uses `pg_isready` (`docker-compose.yml:309-314`).

Following `scripts/seed-agy-database-rule.sh:63-72`:
- If **both** `PGHOST` and `DATABASE_URL` are unset/empty, report `status: "unconfigured"` rather than probing `localhost:5432`.
- **Critical security rule**: Never pass `DATABASE_URL` (which embeds `POSTGRES_PASSWORD`) as a CLI argument (`argv`, e.g. `pg_isready -d "$DATABASE_URL"`), because command-line arguments are visible to processes reading `/proc/<pid>/cmdline` and `ps`. Instead:
  - When `PGHOST` is set, let `pg_isready` inherit the existing `PG*` environment variables unchanged (no credentials in `argv`).
  - When `PGHOST` is unset and only `DATABASE_URL` is set, parse `hostname`, `port`, `username`, `path` (dbname), and `password` with `urllib.parse.urlparse()` in Python and pass them via the subprocess `env` dictionary (never `argv`).

### Comparison of the Three Probe Strategies

All technical details below were verified against PostgreSQL 19 official docs (`https://www.postgresql.org/docs/current/app-pg-isready.html`), `src/backend/tcop/backend_startup.c`, and `src/interfaces/libpq/fe-connect.c`:

| Criterion | A. Async TCP + `SSLRequest` wire probe | B. `pg_isready -q -t 1` (`postgresql-client-19`) | C. `psql -X -q -t -A -c 'select 1'` |
| --- | --- | --- | --- |
| **Mechanism** | `asyncio.open_connection(host, port)` -> send 8-byte `SSLRequest` (`\x00\x00\x00\x08\x04\xd2\x16\x2f`) -> read 1 byte (`b'S'` or `b'N'`) -> close | `asyncio.create_subprocess_exec("pg_isready", "-q", "-t", "1")` -> libpq `PQpingParams()` -> `internal_ping()` | `asyncio.create_subprocess_exec("psql", "-X", "-q", "-t", "-A", "-c", "select 1")` with `PGCONNECT_TIMEOUT=2` |
| **Subprocess overhead** | None | 1 short-lived process (~10–25 ms) | 1 process + full PG backend auth + SQL query (~25–60 ms) |
| **Distinguishes PG startup/recovery (`57P03`)?** | **No** — in `backend_startup.c:308-360`, `ProcessStartupPacket()` answers `SSLRequest` *before* `switch (cac)` checks `CAC_STARTUP`/`CAC_RECOVERY`/`CAC_SHUTDOWN`/`CAC_TOOMANY` | **Yes** — `fe-connect.c:4951-4952` maps `ERRCODE_CANNOT_CONNECT_NOW` (`57P03`) to exit code `1` (`PQPING_REJECT`) | Yes (fails with error message), but conflates startup with auth/DB failure |
| **PostgreSQL server log noise** | **Zero** on PG 12+ — `backend_startup.c:538-551` explicitly suppresses logging when EOF arrives immediately after `NEGOTIATE_SSL_CODE` response (or on empty TCP close) | **Zero** when `PG*` match (authenticates cleanly); logs failed auth if `PGPASSWORD`/`PGUSER` drifted (per PG 19 `pg_isready` docs *Notes*) | Zero when `PG*` match; logs `FATAL` on password/DB mismatch |
| **Distinguishes "PG up" vs "wrong password"?** | Yes (never authenticates) | Yes — `fe-connect.c:4928-4929` returns `0` (`PQPING_OK`) as soon as `auth_req_received` is true | **No** — fails if user rotated `POSTGRES_PASSWORD` in `.env` after `initdb`, falsely showing DB as down |
| **Timeout control** | `asyncio.wait_for(..., timeout=1.0)` | `-t 1` (libpq connect timeout) + outer `asyncio.wait_for(..., timeout=2.0)` + `proc.kill()` on timeout | `PGCONNECT_TIMEOUT=2` + `-X` (skip `~/.psqlrc`) + outer `asyncio.wait_for(..., timeout=2.5)` |
| **Exit / result mapping** | `b'S'`/`b'N'` -> `ok`; `ConnectionRefusedError`/DNS -> `unreachable`; `TimeoutError` -> `timeout` | `0` -> `ok` (`accepting`); `1` -> `starting` (`rejecting`); `2` -> `unreachable`; `3` -> `misconfigured` | `0` -> `ok`; `2` -> connection/auth failure |

### Recommendation

- **Primary**: Use **`pg_isready -q -t 1`** via `asyncio.create_subprocess_exec` with an outer `asyncio.wait_for(..., timeout=2.0)` (killing and reaping the child on timeout) and a **5–10 s in-memory TTL cache** in the router. It is already installed (`postgresql-client-19`), matches `docker-compose.yml`'s own healthcheck, distinguishes `starting`/`rejecting` (`1`) from `accepting` (`0`) and `unreachable` (`2`), never executes SQL or reads `~/.psqlrc`, and avoids false-down reports when a user changes `.env` credentials after `initdb`.
- **Zero-subprocess fallback** (if `pg_isready` is absent from `PATH` or if an uncached sub-millisecond probe is preferred): Use async TCP + 8-byte `SSLRequest` (`\x00\x00\x00\x08\x04\xd2\x16\x2f`) expecting `b'S'` or `b'N'` within `1.0s`. Because `docker-compose.yml` already gates container start on `depends_on: postgres: condition: service_healthy`, `CAC_STARTUP` is rare after boot, and `backend_startup.c:538-551` guarantees zero PostgreSQL 19 log noise.
- **Avoid `psql -c 'select 1'` on `/` loads**: Too heavy per request, forks a query-executing backend on every probe, and conflates credential/database drift with database unavailability.
- **Secret hygiene**: Never return `PGPASSWORD` or `DATABASE_URL` in status JSON; emit only `status`, `host`, `port`, `database`, `detail_code`.

---

## Probe 4: Git Identity Configuration

### Repository Defaults & Bind Mount

- `scripts/setup.sh:35-36` and `scripts/setup.ps1:52-53` define identical interactive placeholder defaults:
  - `GIT_DEFAULT_NAME = "HolyGravity User"`
  - `GIT_DEFAULT_EMAIL = "mdmt@scigrad.com"`
- `scripts/setup.sh:310-339` copies the host's Git config into `./data/git/config`, which `docker-compose.yml:152` bind-mounts at `/home/dev/.config/git` (so the file inside the container is `/home/dev/.config/git/config`).

### Why Reading Only `/home/dev/.config/git/config` — or Running `git config --global` — Fails Edge Cases

Verified against `git-config(1)` (`https://git-scm.com/docs/git-config` — *FILES*, *--global*, *ENVIRONMENT*) and empirically on `git 2.52.0`:

1. **Python `configparser` does not match Git config semantics**: Git supports `[include]` / `[includeIf]`, `[section "subsection"]`, bare boolean keys without `=`, backslash escapes, and `GIT_CONFIG_GLOBAL` / `GIT_CONFIG_COUNT` environment overrides.
2. **In-container `git config --global` writes to `~/.gitconfig` when `~/.config/git/config` does not yet exist**:
   - Empirically verified: when `~/.config/git/` is an empty bind-mounted directory (e.g., user ran `setup.sh --skip-git-config` or `docker compose up` directly), running `git config --global user.name "Bob"` creates **`/home/dev/.gitconfig`**, NOT `/home/dev/.config/git/config`.
   - Note also a persistence caveat worth surfacing in UX: `/home/dev/.gitconfig` is **not** bind-mounted in `docker-compose.yml` (only `/home/dev/.config/git` is), so an identity stored only in `~/.gitconfig` works for the running container but will not survive `docker compose up --force-recreate`.
3. **`git config --global` single-file reading quirk**:
   - Empirically verified on `git 2.52.0`: when **both** `~/.config/git/config` (containing `user.name` and `user.email`) and `~/.gitconfig` (overriding only `user.name`) exist:
     - `git config --global --get user.email` returns **exit 1 (empty)** — `--global` reads only `~/.gitconfig` and skips `~/.config/git/config`!
     - `git config --get user.email` (without `--global`, run outside any Git repo) returns **`mdmt@scigrad.com`** — reading `/etc/gitconfig` → `$XDG_CONFIG_HOME/git/config` → `~/.gitconfig` in the exact precedence order used by `git commit`.

### Recommended Probe

Run one async subprocess (`~4–14 ms`, timeout `1.0 s`) with `cwd="/"` (so no `.git/config` inside `/workspace` can shadow global identity):

```python
["git", "config", "--show-scope", "--show-origin", "--null", "--get-regexp", r"^user\.(name|email)$"]
```

- **Exit codes** (`git-config(1)`): `0` = one or more matches; `1` = neither key is set (not an error); `>= 2` = invalid config file or execution error.
- **Output format (`--null`)**: NUL-terminated records in precedence order (last wins). Each record emits three NUL-delimited fields: `<scope>\0<origin>\0<key>\n<value>\0`, e.g.:
  `global\0file:/home/dev/.config/git/config\0user.name\nReal Dev\0`.
- **Environment overrides** (`git-commit(1)`): Check `GIT_AUTHOR_NAME` / `GIT_COMMITTER_NAME` (overriding `user.name`) and `GIT_AUTHOR_EMAIL` / `GIT_COMMITTER_EMAIL` / `EMAIL` (overriding `user.email`) if non-empty.
- **Placeholder detection & status classification**:
  - `PLACEHOLDER_NAMES = {"HolyGravity User"}` (`scripts/setup.sh:35`, `scripts/setup.ps1:52`)
  - `PLACEHOLDER_EMAILS = {"mdmt@scigrad.com"}` (`scripts/setup.sh:36`, `scripts/setup.ps1:53`)
  - Missing `name` or missing `email` → `status: "unconfigured"`, `detail_code: "git_identity_missing"` (`git commit` will fail with `"Author identity unknown"`).
  - Both set, but `name in PLACEHOLDER_NAMES` or `email in PLACEHOLDER_EMAILS` → `status: "placeholder"`, `detail_code: "git_identity_placeholder"` (commits succeed, but checklist prompts user to customize).
  - Both set and non-placeholder → `status: "ok"`.
  - **Persistence metadata** (from `--show-origin`): Set `persisted: bool` based on whether the winning `name`/`email` origins live under `/home/dev/.config/git/` (persisted mount) vs `/home/dev/.gitconfig` (ephemeral container layer), allowing the UI to warn if identity won't survive container recreation.
- **Secret hygiene**: `user.name` and `user.email` are non-secret commit metadata and safe to display on the authenticated `/` checklist.

---

## Probe 5: Docker Daemon Socket Reachability

### Socket Contract & Entrypoint Setup

- `docker-compose.yml:165` bind-mounts `${HOLYGRAVITY_DOCKER_SOCKET:-/var/run/docker.sock}:/var/run/docker.sock` (users may remove it via `compose.override.yml` if they opt out of Docker-out-of-Docker).
- `scripts/entrypoint.sh:96-146` (`prepare_docker_socket`) adds `dev` to the socket's GID group (or container `root` group for Docker Desktop `root:root` gid 0) without modifying host permissions.

### Docker Engine `/_ping` API Specification (Primary Source)

From the official Docker Engine OpenAPI specification (`moby/moby` `api/swagger.yaml` — `GET /_ping` & `HEAD /_ping`) and verified live against `/var/run/docker.sock` (`0.83 ms` round-trip):

- **Endpoint**: Unversioned `GET /_ping` (or `HEAD /_ping`).
- **Expected response**: HTTP `200 OK`, `Content-Type: text/plain; charset=utf-8`, body `"OK"` (2 bytes).
- **Non-secret response headers**: `Api-Version` (e.g. `1.56`), `Builder-Version`, `Docker-Experimental`, `Ostype` (e.g. `linux`), `Swarm`, `Cache-Control: no-cache, no-store, must-revalidate`.
- **Zero-cost body**: `GET /_ping` returns only 2 bytes (`OK`) and lets the probe validate both status `200` and body `"OK"` (guarding against a non-Docker service bound to the socket).

### `aiohttp.UnixConnector` Implementation Details (Primary Source)

From `aiohttp` `v3.14.5` official documentation (`docs/client_advanced.rst` & `docs/client_reference.rst` — `UnixConnector` & `ClientTimeout`):

1. **Resolve socket path**:
   - Check `DOCKER_HOST`:
     - Unset/empty → `/var/run/docker.sock`.
     - Starts with `unix://` → strip `unix://` (e.g., `unix:///var/run/docker.sock` → `/var/run/docker.sock`).
     - Any other scheme (`tcp://`, `ssh://`, `npipe://`) → do not probe `/var/run/docker.sock`; return `status: "external_host"` (or `GET <tcp_url>/_ping` only if plain HTTP loopback).
2. **Pre-flight filesystem check** (pure Python, <0.1 ms, gives exact actionable diagnostics before opening a socket):
   - `os.stat(socket_path)` raises `FileNotFoundError` → `status: "unmounted"`, `detail_code: "socket_not_mounted"` (normal when user removed the socket mount).
   - `not stat.S_ISSOCK(st.st_mode)` → `status: "error"`, `detail_code: "not_a_socket"`.
   - `not os.access(socket_path, os.R_OK | os.W_OK)` → `status: "permission_denied"`, `detail_code: "socket_permission_denied"` (indicates `dev` is not in the socket's GID group).
3. **Async HTTP ping via `aiohttp.UnixConnector`**:
   - URL still uses `http://localhost/_ping` (`aiohttp` routes to the Unix socket and uses `localhost` for the required `Host` header).
   - Set **`force_close=True`** on `UnixConnector(path=socket_path, force_close=True)`:
     - Prevents stale keep-alive connections if the host Docker daemon restarts and recreates `/var/run/docker.sock` with a new inode.
     - Prevents holding an idle FD to the host Docker daemon between probes.
   - Always close the `ClientSession` (either `async with aiohttp.ClientSession(connector=UnixConnector(path, force_close=True), timeout=timeout) as session:` per uncached probe, or a dedicated app-managed session closed in `app.on_cleanup` when `socket_path` is fixed).
   - Strict timeout: `aiohttp.ClientTimeout(total=1.5, sock_connect=0.5, sock_read=1.0)`.
   - Validate `resp.status == 200 and (await resp.text()).strip() == "OK"` → `status: "ok"`, `api_version: resp.headers.get("Api-Version")`, `os_type: resp.headers.get("Ostype")`.
   - Exception mapping:
     - `PermissionError` → `status: "permission_denied"`
     - `FileNotFoundError` → `status: "unmounted"`
     - `ConnectionRefusedError` / `aiohttp.ClientConnectorError` → `status: "unreachable"`, `detail_code: "daemon_not_responding"`
     - `asyncio.TimeoutError` → `status: "timeout"`, `detail_code: "daemon_ping_timeout"`
- **Secret hygiene**: `/_ping` returns no container metadata, credentials, or host paths; never call `/info` or `/containers/json` for this checklist item.

---

## Cross-Cutting Orchestration in `scripts/terminal-router.py`

To keep `/` fast, resilient, and safe under concurrent browser tabs:

1. **Dedicated authenticated endpoint (`GET /api/status`)**: Guarded by the existing `is_authenticated(request)` HTTP Basic Auth check (`scripts/terminal-router.py:92-105,342-348`). Returning JSON from `/api/status` (or embedding a cached snapshot into `/` and refreshing asynchronously) guarantees `/` HTML never stalls if a host daemon or database is slow to time out.
2. **Parallel execution with fault isolation**: Run all five probes concurrently via `asyncio.gather(..., return_exceptions=True)` so worst-case latency is `max(probe_timeouts)` (≤ 2.0 s), not the sum, and a failure in one probe never fails the other four.
3. **Short in-memory TTL cache + single-flight lock**: Cache the aggregated probe result for **5 seconds** (bypassable with `?refresh=1` from an explicit "Recheck" button) behind an `asyncio.Lock` so rapid page reloads or multiple tabs never trigger a subprocess storm of `pg_isready` / `git config`.
4. **Uniform non-secret response schema**: Every probe returns only structured, non-secret fields:
   ```json
   {
     "checked_at": "2026-12-07T01:05:08Z",
     "checks": {
       "agy":      { "status": "ok|unconfigured|misconfigured|corrupted|expired", "mode": "oauth|gemini_api_key|adc", "detail_code": "..." },
       "gh":       { "status": "ok|unconfigured|warning|corrupted", "source": "env|hosts.yml", "hosts": ["github.com"], "user": "..." },
       "postgres": { "status": "ok|starting|unreachable|unconfigured|misconfigured|timeout", "host": "postgres", "port": 5432, "database": "holygravity" },
       "git":      { "status": "ok|placeholder|unconfigured|error", "name": "...", "email": "...", "persisted": true },
       "docker":   { "status": "ok|unmounted|permission_denied|unreachable|timeout|external_host", "api_version": "1.56" }
     }
   }
   ```
5. **Subprocess cleanup invariant**: Every `asyncio.create_subprocess_exec` (`pg_isready`, `git config`) must use `stdin=asyncio.subprocess.DEVNULL` and on `asyncio.TimeoutError` must call `proc.kill()` followed by `await proc.wait()` to prevent zombie processes inside the container.

---

## Primary Sources

- **HolyGravity repository**:
  - `docs/antigravity-auth.md` (lines 29–30, 74–168) — OAuth token path, `0600` mode, `GEMINI_API_KEY`, `AGY_ADC_AUTH`, concurrent-token `{"token": null}` race.
  - `docker-compose.yml` (lines 75–77, 140, 152, 165, 173–227, 309–314) — mounts, `PG*`/`DATABASE_URL` env contract, Postgres `pg_isready` healthcheck, Docker socket mount.
  - `scripts/entrypoint.sh` (lines 96–146) — `prepare_docker_socket()` GID group assignment.
  - `scripts/setup.sh` (lines 35–36, 246–339) & `scripts/setup.ps1` (lines 52–53) — Git placeholder defaults (`HolyGravity User`, `mdmt@scigrad.com`) and `./data/git/config` copy behavior.
  - `scripts/seed-agy-database-rule.sh` (lines 63–72) — `PGHOST`/`DATABASE_URL` unconfigured detection.
  - `scripts/terminal-router.py` (lines 92–105, 342–378) & `s6-overlay/s6-rc.d/terminal-router/run` (lines 15–19) — runtime user/HOME/cwd and auth gate.
  - `scripts/install-developer-tools.sh` (lines 76, 275–287) & `Dockerfile` (lines 191, 230–247) — installed Python 3.14.10, `aiohttp==3.14.5`, `pyyaml==6.0.3`, `postgresql-client-19`, `gh 2.106.1`.
  - `tests/agy_session_smoke.sh` (line 58) — authoritative token path contract.
- **Antigravity CLI official documentation**:
  - `https://antigravity.google/docs/install.md` — Gemini API key (`modelProvider: "gemini"` + `GEMINI_API_KEY` coupling), ADC (`AGY_ADC_AUTH=true`), OAuth flow.
  - `https://antigravity.google/docs/cli/reference.md` — `settings.json` keys (`modelProvider`).
  - `https://antigravity.google/docs/enterprise.md` — headless ADC setup & resolution order.
  - Live `antigravity-oauth-token` file schema inspection (key names/types only, zero secret values inspected or recorded).
- **Google Cloud ADC official documentation**:
  - `https://cloud.google.com/docs/authentication/application-default-credentials` — ADC search order (`GOOGLE_APPLICATION_CREDENTIALS`, `$HOME/.config/gcloud/application_default_credentials.json`).
- **GitHub CLI (`gh`) official docs & source**:
  - `gh help environment` & `gh help auth status` (`gh 2.103.3`).
  - `https://github.com/cli/go-gh/blob/trunk/pkg/auth/auth.go` — env var precedence (`GH_TOKEN`, `GITHUB_TOKEN`, `GH_ENTERPRISE_TOKEN`, `GITHUB_ENTERPRISE_TOKEN`).
  - `https://github.com/cli/cli/blob/trunk/internal/config/config.go` & `internal/config/refreshable.go` — multi-account `users:` map, `oauth_token`, and `refreshable_oauth_token`.
  - `https://github.com/cli/cli/blob/trunk/pkg/cmd/auth/status/status.go` — live HTTP API calls and token-refresh/removal side effects.
- **PostgreSQL 19 official docs & source**:
  - `https://www.postgresql.org/docs/current/app-pg-isready.html` — exit statuses `0–3`, `-t` timeout, `libpq` env vars, server log note.
  - `https://github.com/postgres/postgres/blob/master/src/interfaces/libpq/fe-connect.c` (`PQpingParams`, `internal_ping`) — `auth_req_received` and `ERRCODE_CANNOT_CONNECT_NOW` handling.
  - `https://github.com/postgres/postgres/blob/master/src/backend/tcop/backend_startup.c` (`BackendInitialize`, `ProcessStartupPacket`) — silent EOF handling after `NEGOTIATE_SSL_CODE` / empty connect, and `switch (cac)` ordering after `ProcessStartupPacket`.
- **Git official documentation & empirical verification**:
  - `https://git-scm.com/docs/git-config` (`FILES`, `--global`, `ENVIRONMENT`) and empirical verification on `git 2.52.0`.
- **Docker Engine API & `aiohttp` official documentation**:
  - `https://github.com/moby/moby/blob/master/api/swagger.yaml` (`/_ping` `GET`/`HEAD` spec) and empirical Unix-socket `GET /_ping` verification.
  - `aiohttp` `v3.14.5` (`docs/client_advanced.rst`, `docs/client_reference.rst` — `UnixConnector`, `ClientSession`, `ClientTimeout`).
