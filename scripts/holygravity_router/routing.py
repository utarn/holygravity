"""Route resolution for the HolyGravity terminal router."""
from __future__ import annotations

from typing import Optional

from .config import (
    DEFAULT_AGY_BACKEND,
    DEFAULT_PGADMIN_BACKEND,
    DEFAULT_SHELL_BACKEND,
)


def resolve_proxy_route(
    raw_path: str,
    *,
    shell_backend: str = DEFAULT_SHELL_BACKEND,
    agy_backend: str = DEFAULT_AGY_BACKEND,
    pgadmin_backend: str = DEFAULT_PGADMIN_BACKEND,
) -> Optional[tuple[str, str]]:
    """Map an encoded request target to ``(backend_url, target_path)``.

    ``raw_path`` is the encoded request target, e.g. ``/agy/ws?arg=x``.
    """
    path, separator, query = raw_path.partition("?")
    suffix = f"?{query}" if separator else ""

    if path in ("/shell", "/shell/"):
        return shell_backend, "/shell/" + suffix
    if path.startswith("/shell/"):
        return shell_backend, raw_path
    if path in ("/agy", "/agy/"):
        return agy_backend, "/agy/" + suffix
    if path.startswith("/agy/"):
        return agy_backend, raw_path
    if path in ("/database", "/database/"):
        return pgadmin_backend, "/database/" + suffix
    if path.startswith("/database/"):
        # pgAdmin runs with SCRIPT_NAME=/database, so Gunicorn requires the
        # prefix on every upstream request: forward the path unchanged.
        return pgadmin_backend, raw_path
    if path == "/":
        # Land authenticated browsers on the shell terminal. The ttyd frontend
        # derives its endpoints from window.location.pathname, so a browser
        # sitting at "/" asks for "/ws" and "/token": map those to the shell
        # backend as well so the landing page is a usable terminal.
        return shell_backend, "/shell/" + suffix
    if path in ("/ws", "/token"):
        return shell_backend, "/shell" + raw_path
    return None
