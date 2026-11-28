#!/usr/bin/env python3
"""Scan tracked files for high-confidence credentials; no secret values are printed."""

import re
import subprocess
from pathlib import Path

PATTERNS = [
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(rb"\b[0-9]{7,12}:[A-Za-z0-9_-]{30,}\b"),
    re.compile(rb"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(rb"ocid1\.[a-z]+\.[a-z0-9]+\.[a-z0-9.-]*[a-z0-9]{50,}"),
]


def main() -> int:
    paths = subprocess.check_output(["git", "ls-files", "-z"]).split(b"\0")
    failures = []
    for encoded in paths:
        if not encoded:
            continue
        path = Path(encoded.decode())
        if path.is_file() and any(p.search(path.read_bytes()) for p in PATTERNS):
            failures.append(str(path))
    for name in failures:
        print(f"Possible secret in {name}; inspect privately")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
