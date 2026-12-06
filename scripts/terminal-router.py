#!/usr/bin/env python3
# ==============================================================================
# HolyGravity — terminal router
#
# ttyd serves exactly one command per process, so HolyGravity runs two ttyd
# instances on loopback and exposes a single public port:
#
#   0.0.0.0:7681 (this router)
#     /shell[/...]    -> 127.0.0.1:7682  ttyd -b /shell bash -l
#     /agy[/...]      -> 127.0.0.1:7683  ttyd -b /agy  tmux new -A -s agy agy
#     /database[/...] -> pgadmin:80       pgAdmin 4 (server mode, SCRIPT_NAME)
#     /               -> the shell terminal (after authentication)
#
# Every request is authenticated here with HTTP Basic auth (username empty,
# password TTYD_PASSWORD) before it is proxied. Each ttyd keeps its own
# credential as defense in depth. The original Host and Origin headers are
# preserved so ttyd's --check-origin WebSocket guard keeps working behind the
# router. WebSocket upgrades are proxied frame by frame.
# ==============================================================================
from __future__ import annotations

import asyncio
import base64
import binascii
import hmac
import logging
import os
import sys
from typing import Optional

from aiohttp import ClientSession, ClientTimeout, WSMsgType, web
from multidict import CIMultiDict

from terminal_router_html import is_terminal_index, rewrite_response

LOGGER = logging.getLogger("terminal-router")

SHELL_BACKEND = "http://127.0.0.1:7682"
AGY_BACKEND = "http://127.0.0.1:7683"
# pgAdmin is a sibling container on the `holygravity` bridge network. It is
# never published to the host; the authenticated router is the only way in.
PGADMIN_BACKEND = os.environ.get(
    "HOLYGRAVITY_PGADMIN_BACKEND", "http://pgadmin:80"
)
PGADMIN_PREFIX = "/database"

LISTEN_HOST = os.environ.get("HOLYGRAVITY_ROUTER_HOST", "0.0.0.0")
LISTEN_PORT = int(os.environ.get("HOLYGRAVITY_ROUTER_PORT", "7681"))

# Hop-by-hop headers must not be forwarded by an HTTP proxy.
HOP_BY_HOP = frozenset(
    {
        "connection",
        "keep-alive",
        "proxy-authenticate",
        "proxy-authorization",
        "te",
        "trailer",
        "trailers",
        "transfer-encoding",
        "upgrade",
    }
)
REQUEST_EXCLUDE = HOP_BY_HOP | {"content-length"}
RESPONSE_EXCLUDE = HOP_BY_HOP | {"content-length"}

# Headers the WebSocket client session generates itself.
WS_EXCLUDE = HOP_BY_HOP | {
    "content-length",
    "sec-websocket-key",
    "sec-websocket-version",
    "sec-websocket-extensions",
    "sec-websocket-protocol",
}

WWW_AUTHENTICATE = 'Basic realm="holygravity"'


def _password() -> bytes:
    value = os.environ.get("TTYD_PASSWORD")
    if not value:
        raise SystemExit(
            "[terminal-router] ERROR: TTYD_PASSWORD is empty; "
            "Compose defaults it to mdmt."
        )
    return value.encode("utf-8")


EXPECTED_CREDENTIALS = b":" + _password()


def is_authenticated(request: web.Request) -> bool:
    """Validate an HTTP Basic credential exactly like ttyd's ``-c :password``."""
    header = request.headers.get("Authorization")
    if not header:
        return False
    scheme, _, encoded = header.partition(" ")
    if scheme.lower() != "basic" or not encoded:
        return False
    try:
        decoded = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        return False
    return hmac.compare_digest(decoded, EXPECTED_CREDENTIALS)


def route(raw_path: str) -> Optional[tuple[str, str]]:
    """Map a request path (including query string) to a backend and target URL.

    ``raw_path`` is the encoded request target, e.g. ``/agy/ws?arg=x``.
    """
    path, separator, query = raw_path.partition("?")
    suffix = f"?{query}" if separator else ""

    if path in ("/shell", "/shell/"):
        return SHELL_BACKEND, "/shell/" + suffix
    if path.startswith("/shell/"):
        return SHELL_BACKEND, raw_path
    if path in ("/agy", "/agy/"):
        return AGY_BACKEND, "/agy/" + suffix
    if path.startswith("/agy/"):
        return AGY_BACKEND, raw_path
    if path in ("/database", "/database/"):
        return PGADMIN_BACKEND, "/database/" + suffix
    if path.startswith("/database/"):
        # pgAdmin runs with SCRIPT_NAME=/database, so Gunicorn requires the
        # prefix on every upstream request: forward the path unchanged.
        return PGADMIN_BACKEND, raw_path
    if path == "/":
        # Land authenticated browsers on the shell terminal. The ttyd frontend
        # derives its endpoints from window.location.pathname, so a browser
        # sitting at "/" asks for "/ws" and "/token": map those to the shell
        # backend as well so the landing page is a usable terminal.
        return SHELL_BACKEND, "/shell/" + suffix
    if path in ("/ws", "/token"):
        return SHELL_BACKEND, "/shell" + raw_path
    return None


def forward_request_headers(request: web.Request) -> dict[str, str]:
    headers: dict[str, str] = {}
    for name, value in request.headers.items():
        if name.lower() in REQUEST_EXCLUDE:
            continue
        headers[name] = value
    return headers


# pgAdmin trusts these upstream headers unconditionally, so the router must
# overwrite (never forward) any client-supplied value. X-Script-Name and
# SCRIPT_NAME must agree, and the path must stay prefixed for Gunicorn.
PGADMIN_HEADER_OVERRIDES = frozenset(
    {
        "x-script-name",
        "x-scheme",
        "x-forwarded-for",
        "x-forwarded-host",
        "x-forwarded-port",
        "x-forwarded-prefix",
        "x-forwarded-proto",
    }
)


def pgadmin_headers(
    request: web.Request, headers: dict[str, str]
) -> dict[str, str]:
    """Add the subpath/reverse-proxy contract pgAdmin expects."""
    for name in list(headers):
        if name.lower() in PGADMIN_HEADER_OVERRIDES:
            del headers[name]
    headers["X-Script-Name"] = PGADMIN_PREFIX
    headers["X-Scheme"] = request.scheme
    headers["X-Forwarded-Proto"] = request.scheme
    if request.remote:
        headers["X-Forwarded-For"] = request.remote
    host = request.headers.get("Host", "")
    _, _, port = host.rpartition(":")
    if port.isdigit():
        headers["X-Forwarded-Port"] = port
    return headers


def forward_websocket_headers(request: web.Request) -> dict[str, str]:
    headers: dict[str, str] = {}
    for name, value in request.headers.items():
        if name.lower() in WS_EXCLUDE:
            continue
        headers[name] = value
    return headers


def websocket_protocols(request: web.Request) -> list[str]:
    value = request.headers.get("Sec-WebSocket-Protocol", "")
    return [item.strip() for item in value.split(",") if item.strip()]


def is_websocket_upgrade(request: web.Request) -> bool:
    upgrade = request.headers.get("Upgrade", "").lower()
    connection = request.headers.get("Connection", "").lower()
    return upgrade == "websocket" and "upgrade" in connection


async def proxy_http(
    session: ClientSession, request: web.Request, backend: str, target: str
) -> web.StreamResponse:
    url = backend + target
    body = await request.read()
    headers = forward_request_headers(request)
    if backend == PGADMIN_BACKEND:
        headers = pgadmin_headers(request, headers)
    index_request = is_terminal_index(request.method, target)
    if index_request:
        # The client may accept gzip, but the index must reach us uncompressed
        # so the keyboard toggle can be injected. Strip its header and tell
        # aiohttp not to add its own default Accept-Encoding.
        headers = {
            name: value
            for name, value in headers.items()
            if name.lower() != "accept-encoding"
        }

    try:
        async with session.request(
            request.method,
            url,
            headers=headers,
            data=body,
            allow_redirects=False,
            skip_auto_headers=("Accept-Encoding",) if index_request else (),
        ) as upstream:
            response_headers = CIMultiDict()
            for name, value in upstream.headers.items():
                if name.lower() in RESPONSE_EXCLUDE:
                    continue
                response_headers.add(name, value)
            payload = await upstream.read()
            payload, encoding_removed = rewrite_response(
                request.method,
                target,
                payload,
                upstream.headers.get("Content-Type", ""),
                upstream.headers.get("Content-Encoding", ""),
            )
            if encoding_removed and "Content-Encoding" in response_headers:
                del response_headers["Content-Encoding"]
            return web.Response(
                status=upstream.status,
                headers=response_headers,
                body=payload,
            )
    except asyncio.CancelledError:
        raise
    except Exception as error:  # noqa: BLE001 - surface as 502 to the client
        LOGGER.warning("upstream %s failed: %s", url, error)
        return web.Response(status=502, text="Bad Gateway\n")


async def proxy_websocket(
    session: ClientSession, request: web.Request, backend: str, target: str
) -> web.StreamResponse:
    ws_url = "ws://" + backend.split("://", 1)[1] + target
    protocols = websocket_protocols(request)
    headers = forward_websocket_headers(request)

    try:
        upstream = await session.ws_connect(
            ws_url,
            headers=headers,
            protocols=protocols,
            max_msg_size=0,
            autoping=True,
            compress=0,
        )
    except asyncio.CancelledError:
        raise
    except Exception as error:  # noqa: BLE001 - surface as 502 to the client
        LOGGER.warning("websocket upstream %s failed: %s", ws_url, error)
        return web.Response(status=502, text="Bad Gateway\n")

    downstream = web.WebSocketResponse(
        protocols=protocols, max_msg_size=0, autoping=True, compress=True
    )
    try:
        await downstream.prepare(request)
    except Exception:
        await upstream.close()
        raise

    async def downstream_to_upstream() -> None:
        async for message in downstream:
            if message.type == WSMsgType.TEXT:
                await upstream.send_str(message.data)
            elif message.type == WSMsgType.BINARY:
                await upstream.send_bytes(message.data)
            elif message.type in (
                WSMsgType.CLOSE,
                WSMsgType.CLOSING,
                WSMsgType.CLOSED,
                WSMsgType.ERROR,
            ):
                break

    async def upstream_to_downstream() -> None:
        async for message in upstream:
            if message.type == WSMsgType.TEXT:
                await downstream.send_str(message.data)
            elif message.type == WSMsgType.BINARY:
                await downstream.send_bytes(message.data)
            elif message.type in (
                WSMsgType.CLOSE,
                WSMsgType.CLOSING,
                WSMsgType.CLOSED,
                WSMsgType.ERROR,
            ):
                break

    tasks = [
        asyncio.create_task(downstream_to_upstream()),
        asyncio.create_task(upstream_to_downstream()),
    ]
    try:
        done, pending = await asyncio.wait(
            tasks, return_when=asyncio.FIRST_COMPLETED
        )
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        for task in done:
            if task.cancelled():
                continue
            exception = task.exception()
            if exception is not None:
                LOGGER.debug("websocket pump ended with %r", exception)
    finally:
        await downstream.close()
        await upstream.close()
    return downstream


async def handle(request: web.Request) -> web.StreamResponse:
    if not is_authenticated(request):
        return web.Response(
            status=401,
            headers={"WWW-Authenticate": WWW_AUTHENTICATE},
            text="401: Unauthorized\n",
        )

    destination = route(request.raw_path)
    if destination is None:
        return web.Response(status=404, text="Not Found\n")

    backend, target = destination
    session: ClientSession = request.app["session"]
    if is_websocket_upgrade(request):
        return await proxy_websocket(session, request, backend, target)
    return await proxy_http(session, request, backend, target)


async def session_startup(app: web.Application) -> None:
    app["session"] = ClientSession(
        auto_decompress=False,
        timeout=ClientTimeout(total=None, connect=10, sock_connect=10),
    )


async def session_cleanup(app: web.Application) -> None:
    await app["session"].close()


def create_app() -> web.Application:
    app = web.Application(client_max_size=16 * 1024 * 1024)
    app.router.add_route("*", "/{tail:.*}", handle)
    app.on_startup.append(session_startup)
    app.on_cleanup.append(session_cleanup)
    return app


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        stream=sys.stderr,
        format="[terminal-router] %(levelname)s %(message)s",
    )
    LOGGER.info(
        "listening on %s:%s (shell=%s, agy=%s, database=%s)",
        LISTEN_HOST,
        LISTEN_PORT,
        SHELL_BACKEND,
        AGY_BACKEND,
        PGADMIN_BACKEND,
    )
    web.run_app(
        create_app(),
        host=LISTEN_HOST,
        port=LISTEN_PORT,
        access_log=None,
        print=None,
    )


if __name__ == "__main__":
    main()
