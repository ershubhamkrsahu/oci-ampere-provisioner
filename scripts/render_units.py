#!/usr/bin/env python3
"""Render units without installing or starting services."""

import argparse
import re
from pathlib import Path

from oci_provisioner.config import load


def render(root: Path, user: str, output: Path) -> None:
    root = root.resolve()
    if not re.fullmatch(r"/[A-Za-z0-9_./-]+", str(root)) or not re.fullmatch(
        r"[a-z_][a-z0-9_-]*", user
    ):
        raise ValueError(
            "Use a conventional username and installation path without spaces or escapes"
        )
    config = load(root / "config.local.toml")
    replacements = {
        "@ROOT@": str(root),
        "@USER@": user,
        "@MINIMUM@": str(config["retry"]["minimum_seconds"]),
        "@JITTER@": str(config["retry"]["maximum_seconds"] - config["retry"]["minimum_seconds"]),
    }
    output.mkdir(parents=True, exist_ok=True)
    for source in (root / "deployment/systemd").glob("oci-*.*"):
        content = source.read_text()
        for key, value in replacements.items():
            content = content.replace(key, value)
        (output / source.name).write_text(content)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--user", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    render(args.root, args.user, args.output)
