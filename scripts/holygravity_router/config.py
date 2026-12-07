"""Configuration primitives for the HolyGravity terminal router."""
from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

DEFAULT_SHELL_BACKEND = "http://127.0.0.1:7682"
DEFAULT_AGY_BACKEND = "http://127.0.0.1:7683"
DEFAULT_PGADMIN_BACKEND = "http://pgadmin:80"
PGADMIN_PREFIX = "/database"

DEFAULT_LISTEN_HOST = "0.0.0.0"
DEFAULT_LISTEN_PORT = 7681
DEFAULT_WORKSPACE_ROOT = "/workspace"

WWW_AUTHENTICATE = 'Basic realm="holygravity"'


def load_password(env: Mapping[str, str] | None = None) -> bytes:
    """Return the required TTYD_PASSWORD as UTF-8 bytes or exit closed."""
    source = os.environ if env is None else env
    value = source.get("TTYD_PASSWORD")
    if not value:
        raise SystemExit(
            "[terminal-router] ERROR: TTYD_PASSWORD is empty; "
            "Compose defaults it to mdmt."
        )
    return value.encode("utf-8")


@dataclass(frozen=True)
class RouterConfig:
    """Immutable runtime settings for the terminal router."""

    password: bytes
    shell_backend: str = DEFAULT_SHELL_BACKEND
    agy_backend: str = DEFAULT_AGY_BACKEND
    pgadmin_backend: str = DEFAULT_PGADMIN_BACKEND
    pgadmin_prefix: str = PGADMIN_PREFIX
    listen_host: str = DEFAULT_LISTEN_HOST
    listen_port: int = DEFAULT_LISTEN_PORT
    workspace_root: str = DEFAULT_WORKSPACE_ROOT

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> RouterConfig:
        source = os.environ if env is None else env
        return cls(
            password=load_password(source),
            shell_backend=source.get(
                "HOLYGRAVITY_SHELL_BACKEND", DEFAULT_SHELL_BACKEND
            ),
            agy_backend=source.get(
                "HOLYGRAVITY_AGY_BACKEND", DEFAULT_AGY_BACKEND
            ),
            pgadmin_backend=source.get(
                "HOLYGRAVITY_PGADMIN_BACKEND", DEFAULT_PGADMIN_BACKEND
            ),
            pgadmin_prefix=PGADMIN_PREFIX,
            listen_host=source.get(
                "HOLYGRAVITY_ROUTER_HOST", DEFAULT_LISTEN_HOST
            ),
            listen_port=int(
                source.get(
                    "HOLYGRAVITY_ROUTER_PORT", str(DEFAULT_LISTEN_PORT)
                )
            ),
            workspace_root=source.get(
                "HOLYGRAVITY_WORKSPACE_ROOT", DEFAULT_WORKSPACE_ROOT
            ),
        )
