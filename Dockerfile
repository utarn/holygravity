# syntax=docker/dockerfile:1
# ==============================================================================
# HolyGravity — Antigravity-first coding container
#
# Standalone, amd64-only, Debian bookworm image. It vendors the pinned
# Antigravity CLI (`agy`) and a password-protected ttyd browser terminal.
# s6-overlay supervises the terminal service.
#
# Build:
#   docker buildx build --platform linux/amd64 -t holygravity:local .
# ==============================================================================

ARG DEBIAN_BASE=debian:12

# ------------------------------------------------------------------------------
# Stage: artifacts — download and verify every third-party binary once so the
# runtime stage never needs network access.
# ------------------------------------------------------------------------------
FROM --platform=linux/amd64 ${DEBIAN_BASE} AS artifacts

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl jq xz-utils \
    && rm -rf /var/lib/apt/lists/*

# --- s6-overlay 3.2.3.2 (amd64) -----------------------------------------------
ARG S6_OVERLAY_VERSION=3.2.3.2
ARG S6_OVERLAY_NOARCH_SHA256=5379750ed30a84bbd2e2dd74847ba6b5bd29cd0b2e3ea2ec58049b57eb2eda12
ARG S6_OVERLAY_AMD64_SHA256=e6befcc96a437a3831386ecfc51808c5d3e939dc5fe3c02ae9284599e8aa2408

# --- Antigravity CLI 1.5.24 (linux_amd64) -------------------------------------
ARG AGY_VERSION=1.5.24
ARG AGY_BUILD=1.5.24-5270640559783936
ARG AGY_MANIFEST_URL=https://antigravity-cli-auto-updater-974169037036.us-central1.run.app/manifests/linux_amd64.json
ARG AGY_ARTIFACT_URL=https://storage.googleapis.com/antigravity-public/antigravity-cli/1.5.24-5270640559783936/linux-x64/cli_linux_x64.tar.gz
ARG AGY_ARTIFACT_SHA512=00366289579d1e30e65a8b98ffff59ede938f3c2faf0b216701e2c78f0e9b71406026a93fced86aec98746e52f4c509cf7f5a2a96831d0441de1f34da1e20fe4

# --- ttyd 1.7.7 (static x86_64) -----------------------------------------------
ARG TTYD_VERSION=1.7.7
ARG TTYD_AMD64_SHA256=8a217c968aba172e0dbf3f34447218dc015bc4d5e59bf51db2f2cd12b7be4f55

# Download order: s6-overlay (SHA-256), ttyd (SHA-256), agy (manifest SHA-512).
RUN set -eux; \
    mkdir -p /out/s6root /out/usr/local/bin /out/home/dev/.local/bin; \
    for asset in noarch x86_64; do \
      case "$asset" in \
        noarch) expected="$S6_OVERLAY_NOARCH_SHA256" ;; \
        x86_64) expected="$S6_OVERLAY_AMD64_SHA256" ;; \
      esac; \
      curl --disable --retry 8 --retry-all-errors --retry-max-time 300 \
        --remove-on-error --connect-timeout 15 --max-time 300 -fsSL \
        -o "/tmp/s6-overlay-${asset}.tar.xz" \
        "https://github.com/just-containers/s6-overlay/releases/download/v${S6_OVERLAY_VERSION}/s6-overlay-${asset}.tar.xz"; \
      echo "${expected}  /tmp/s6-overlay-${asset}.tar.xz" | sha256sum -c -; \
    done; \
    tar -C /out/s6root -Jxpf /tmp/s6-overlay-noarch.tar.xz; \
    tar -C /out/s6root -Jxpf /tmp/s6-overlay-x86_64.tar.xz; \
    rm -f /tmp/s6-overlay-noarch.tar.xz /tmp/s6-overlay-x86_64.tar.xz; \
    curl --disable --retry 8 --retry-all-errors --retry-max-time 300 \
      --remove-on-error --connect-timeout 15 --max-time 300 -fsSL \
      -o /out/usr/local/bin/ttyd \
      "https://github.com/tsl0922/ttyd/releases/download/${TTYD_VERSION}/ttyd.x86_64"; \
    echo "${TTYD_AMD64_SHA256}  /out/usr/local/bin/ttyd" | sha256sum -c -; \
    chmod 0755 /out/usr/local/bin/ttyd; \
    curl --disable --retry 8 --retry-all-errors --retry-max-time 300 \
      --remove-on-error --connect-timeout 15 --max-time 300 -fsSL \
      -o /tmp/agy-manifest.json "$AGY_MANIFEST_URL"; \
    manifest_version="$(jq -r '.version' /tmp/agy-manifest.json)"; \
    manifest_url="$(jq -r '.url' /tmp/agy-manifest.json)"; \
    manifest_sha512="$(jq -r '.sha512' /tmp/agy-manifest.json)"; \
    test "$manifest_version" = "$AGY_VERSION"; \
    test "$manifest_url" = "$AGY_ARTIFACT_URL"; \
    test "$manifest_sha512" = "$AGY_ARTIFACT_SHA512"; \
    curl --disable --retry 8 --retry-all-errors --retry-max-time 300 \
      --remove-on-error --connect-timeout 15 --max-time 300 -fsSL \
      -o /tmp/agy.tar.gz "$AGY_ARTIFACT_URL"; \
    echo "${manifest_sha512}  /tmp/agy.tar.gz" | sha512sum -c -; \
    mkdir -p /tmp/agy-extract; \
    tar -xzf /tmp/agy.tar.gz -C /tmp/agy-extract antigravity; \
    install -m 0755 /tmp/agy-extract/antigravity /out/home/dev/.local/bin/agy; \
    ln -sfn agy /out/home/dev/.local/bin/antigravity; \
    rm -rf /tmp/agy-extract /tmp/agy.tar.gz /tmp/agy-manifest.json

# ------------------------------------------------------------------------------
# Stage: runtime — assemble the amd64 runtime image.
# ------------------------------------------------------------------------------
FROM --platform=linux/amd64 ${DEBIAN_BASE} AS runtime

ARG TARGETARCH
RUN if [ "$TARGETARCH" != "amd64" ]; then \
      echo "HolyGravity is amd64-only; requested TARGETARCH=${TARGETARCH}" >&2; \
      exit 1; \
    fi

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    AGY_CLI_DISABLE_AUTO_UPDATE=true \
    PATH="/home/dev/.local/bin:${PATH}"

# Runtime dependencies only: bash login shell, tmux, ttyd, agy, s6-overlay.
RUN apt-get update && apt-get install -y --no-install-recommends \
    bash ca-certificates curl git less passwd procps tmux tzdata \
    && rm -rf /var/lib/apt/lists/*

# Non-root runtime user. Default UID/GID match the first host user; the
# entrypoint remaps them from PUID/PGID at startup.
RUN groupadd --gid 1000 dev \
    && useradd --uid 1000 --gid dev --create-home \
       --home-dir /home/dev --shell /bin/bash dev

# s6-overlay (/init, /command, /package, /etc/s6-overlay) and pinned binaries.
COPY --from=artifacts /out/s6root/ /
COPY --from=artifacts /out/usr/local/bin/ttyd /usr/local/bin/ttyd
COPY --from=artifacts /out/home/dev/.local/bin/agy /home/dev/.local/bin/agy

RUN ln -sfn agy /home/dev/.local/bin/antigravity \
    && chown -R dev:dev /home/dev/.local

# Build-time assertion: the pinned agy version must be the one in the image.
RUN set -eux; \
    agy_version="$(HOME=/tmp /home/dev/.local/bin/agy --version 2>&1)"; \
    printf '[build] agy --version: %s\n' "$agy_version"; \
    printf '%s\n' "$agy_version" | grep -Fq "1.5.24"

# Terminal service definitions and entrypoint.
COPY s6-overlay/s6-rc.d/terminal/type /etc/s6-overlay/s6-rc.d/terminal/type
COPY s6-overlay/s6-rc.d/terminal/run /etc/s6-overlay/s6-rc.d/terminal/run
COPY scripts/entrypoint.sh /usr/local/bin/entrypoint.sh
COPY config/tmux.conf /usr/local/share/holygravity/tmux.conf

RUN chmod 0755 /etc/s6-overlay/s6-rc.d/terminal/run /usr/local/bin/entrypoint.sh \
    && touch /etc/s6-overlay/user-bundles.d/user/contents.d/terminal

# The only long-running web surface is the loopback-published browser terminal.
EXPOSE 7681

WORKDIR /workspace

# Unauthenticated requests must be rejected with HTTP 401, so a 401 is healthy.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:7681/ | grep -q '^401$' || exit 1

# s6-overlay runs as PID 1; the entrypoint prepares the filesystem first.
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]

ARG HOLYGRAVITY_VERSION=0.1.0
LABEL org.opencontainers.image.title="HolyGravity" \
      org.opencontainers.image.description="Antigravity-first coding container" \
      org.opencontainers.image.version=${HOLYGRAVITY_VERSION} \
      org.opencontainers.image.platform="linux/amd64"
