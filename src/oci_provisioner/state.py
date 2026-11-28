"""Durable state and a nonblocking, shared process lock (Linux)."""

import fcntl
import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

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
    def __init__(self, path: Path):
        self.path = path
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.chmod(0o700)

    @contextmanager
    def lock(self):
        with (self.path / "lock").open("a") as handle:
            os.chmod(handle.name, 0o600)
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield

    def read(self):
        path = self.path / "state.json"
        if not path.exists():
            if any((self.path / name).exists() for name in ("hold", "instance.json", "notified")):
                raise ValueError("Legacy state requires manual reconciliation")
            return {"status": "IDLE"}
        data = json.loads(path.read_text())
        if not isinstance(data, dict) or data.get("status") not in STATES:
            raise ValueError("Invalid state; preserve files and reconcile manually")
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

    def write(self, data, name="state.json"):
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
