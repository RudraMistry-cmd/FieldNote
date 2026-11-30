"""Shared-workspace policy for a single authenticated seat and SQLite database."""

import os
import re
import time
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from secrets import compare_digest
from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import Settings

WORKSPACE_MARKER = ".fieldnote-workspace"
WORKSPACE_NAME = re.compile(r"[a-z][a-z0-9-]{1,31}\Z")
_MAX_BODY = 64 * 1024


def shared_database(settings: Settings) -> Path:
    name = settings.shared_workspace
    token = settings.shared_token.get_secret_value() if settings.shared_token else ""
    if not name or not WORKSPACE_NAME.fullmatch(name) or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", token):
        raise RuntimeError("Shared mode requires a valid workspace name and server-side access token.")
    directory = settings.shared_data_dir
    if directory is None or not directory.is_absolute() or directory.is_symlink():
        raise RuntimeError("Shared mode requires an absolute private data directory.")
    marker = directory / WORKSPACE_MARKER
    try:
        if marker.is_symlink() or marker.read_text(encoding="ascii").strip() != name:
            raise OSError
    except (OSError, UnicodeError):
        raise RuntimeError("Initialize the private workspace directory before starting shared mode.") from None
    path = directory / "workspace.sqlite3"
    if any(file.is_symlink() for file in (path, directory / "workspace.sqlite3-wal", directory / "workspace.sqlite3-shm")):
        raise RuntimeError("Shared workspace files may not be symbolic links.")
    if path.exists():
        with path.open("rb") as stream:
            if stream.read(16) != b"SQLite format 3\x00":
                raise RuntimeError("The shared database is invalid. Restore a verified backup before startup.")
    return path


@contextmanager
def workspace_lock(path: Path) -> Iterator[None]:
    lock = path.parent / ".fieldnote-worker.lock"
    if lock.is_symlink():
        raise RuntimeError("The workspace worker lock is invalid.")
    with lock.open("a+b") as stream:
        stream.seek(0)
        try:
            if os.name == "nt":
                from msvcrt import LK_NBLCK, locking

                locking(stream.fileno(), LK_NBLCK, 1)
            else:
                from fcntl import LOCK_EX, LOCK_NB, flock

                flock(stream.fileno(), LOCK_EX | LOCK_NB)
        except OSError:
            raise RuntimeError("This workspace already has an active worker.") from None
        yield


def allowed_origins(settings: Settings, shared: bool) -> list[str]:
    origins = [item.strip().rstrip("/") for item in settings.cors_origins.split(",") if item.strip()]
    if shared:
        for origin in origins:
            parsed = urlsplit(origin)
            if (parsed.scheme != "https" or not parsed.hostname or
                    parsed.path or parsed.query or parsed.fragment or parsed.username or parsed.password or "*" in origin):
                raise RuntimeError("Shared browser origins must be explicit HTTPS origins.")
        if not origins:
            raise RuntimeError("Shared mode requires the hosted frontend HTTPS origin.")
    return origins


class WorkspaceGuard:
    def __init__(self, app: ASGIApp, *, name: str, token: str) -> None:
        self.app = app
        self.name = name.encode("ascii")
        self.authorization = f"Bearer {token}".encode("ascii")
        self.reads: deque[float] = deque()
        self.writes: deque[float] = deque()
        self.denied: deque[float] = deque()
        self.active = 0

    @staticmethod
    def _allow(bucket: deque[float], limit: int) -> bool:
        now = time.monotonic()
        while bucket and bucket[0] <= now - 60:
            bucket.popleft()
        if len(bucket) >= limit:
            return False
        bucket.append(now)
        return True

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def reject(status: int, detail: str) -> None:
            headers = {"Cache-Control": "no-store"}
            if status == 401:
                headers["WWW-Authenticate"] = "Bearer"
            if status == 429:
                headers["Retry-After"] = "15"
            await JSONResponse({"detail": detail}, status, headers=headers)(scope, receive, send)

        async def no_store(message):
            if message["type"] == "http.response.start":
                message.setdefault("headers", []).append((b"cache-control", b"no-store"))
            await send(message)

        if scope["path"] == "/health" and scope["method"] == "GET":
            await self.app(scope, receive, no_store)
            return
        headers = Headers(scope=scope)
        workspace = headers.get("x-fieldnote-workspace", "").encode("latin-1")
        authorization = headers.get("authorization", "").encode("latin-1")
        if not (compare_digest(workspace, self.name) and compare_digest(authorization, self.authorization)):
            if not self._allow(self.denied, 60):
                await reject(429, "Too many unauthorized requests.")
            else:
                await reject(401, "Enter a valid workspace name and access key.")
            return
        mutation = scope["method"] not in {"GET", "HEAD"}
        if (not self._allow(self.writes if mutation else self.reads, 36 if mutation else 240)
                or self.active >= 12):
            await reject(429, "Workspace request limit reached. Try again shortly.")
            return
        self.active += 1
        try:
            if mutation:
                body = bytearray()
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return
                    body.extend(message.get("body", b""))
                    if len(body) > _MAX_BODY:
                        await reject(413, "Request exceeds the shared workspace size limit.")
                        return
                    if not message.get("more_body", False):
                        break
                delivered = False

                async def bounded_receive():
                    nonlocal delivered
                    if not delivered:
                        delivered = True
                        return {"type": "http.request", "body": bytes(body), "more_body": False}
                    return await receive()

                await self.app(scope, bounded_receive, no_store)
            else:
                await self.app(scope, receive, no_store)
        finally:
            self.active -= 1
