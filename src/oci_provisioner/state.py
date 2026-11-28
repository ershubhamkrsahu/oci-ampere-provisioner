"""Durable state and a nonblocking, shared process lock (Linux)."""

import fcntl
import json
import math
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

STATES = {
    "IDLE",
    "REQUEST_PENDING",
    "CAPACITY_UNAVAILABLE",
    "REQUEST_ACCEPTED",
    "WAITING_FOR_INSTANCE",
    "RUNNING",
    "NOTIFIED",
    "PAUSED",
}


class Store:
    def __init__(self, path: Path) -> None:
        if path.is_symlink():
            raise ValueError("State directory must not be a symlink")
        self.path = path
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.chmod(0o700)

    @contextmanager
    def lock(self) -> Iterator[None]:
        fd = os.open(self.path / "lock", os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "a") as handle:
            os.fchmod(handle.fileno(), 0o600)
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield

    def read(self) -> dict[str, Any]:
        path = self.path / "state.json"
        if path.is_symlink():
            raise ValueError("State file must not be a symlink")
        if not path.exists():
            if any(
                (self.path / name).exists()
                for name in ("hold", "instance.json", "notified", "request.json")
            ):
                raise ValueError("Legacy state requires manual reconciliation")
            return {"status": "IDLE"}
        data = json.loads(path.read_text())
        if not isinstance(data, dict) or data.get("status") not in STATES:
            raise ValueError("Invalid state; preserve files and reconcile manually")
        journal = self.path / "request.json"
        if journal.exists():
            if journal.is_symlink():
                raise ValueError("Request journal must not be a symlink")
            request = json.loads(journal.read_text())
            if (
                not isinstance(request, dict)
                or not request.get("token")
                or request.get("token") != data.get("token")
            ):
                raise ValueError(
                    "State and request journal disagree; reconcile using audit records"
                )
            if data["status"] == "IDLE":
                raise ValueError("Prior submission prevents resetting to IDLE")
        for field in ("next_attempt_at", "next_notification_at", "submitted_at"):
            if field in data and (
                type(data[field]) not in (int, float)
                or not math.isfinite(data[field])
                or data[field] < 0
            ):
                raise ValueError("Invalid state timestamp")
        if data["status"] == "REQUEST_PENDING" and not data.get("token"):
            raise ValueError("Pending state missing token")
        if data["status"] in {
            "REQUEST_ACCEPTED",
            "WAITING_FOR_INSTANCE",
            "RUNNING",
            "NOTIFIED",
        } and not data.get("instance_id"):
            raise ValueError("Accepted state missing instance identifier")
        return data

    def write(self, data: dict[str, Any], name: str = "state.json") -> None:
        if name not in {"state.json", "telegram.json", "request.json"}:
            raise ValueError("Unsupported state filename")
        if name == "state.json" and data.get("status") == "REQUEST_PENDING":
            # A separate durable record blocks accidental loss of state.json.
            self.write(data, "request.json")
        fd, temporary = tempfile.mkstemp(dir=self.path)
        try:
            with os.fdopen(fd, "w") as handle:
                json.dump(data, handle)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path / name)
            directory = os.open(self.path, os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
