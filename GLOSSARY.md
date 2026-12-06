# HolyGravity

A containerized development environment that exposes one authenticated browser
entry point for a shell, an agent, and a database UI.

## Language

**Core stack**:
The `holygravity` container, the companion `postgres` service, and the
internal `pgadmin` service defined in `docker-compose.yml`.
_Avoid_: app stack, dev stack

**Terminal router**:
The aiohttp process on container port 7681 that authenticates every request and
proxies to the shell, `agy`, and pgAdmin backends.
_Avoid_: reverse proxy, gateway

**Database route**:
The `/database` path on the terminal router that proxies to pgAdmin. It is not a
published port.
_Avoid_: pgAdmin port, database URL

**Published port**:
A host-port mapping from a service in the Compose file. Every published port
binds `127.0.0.1` by default.
_Avoid_: exposed port, open port
