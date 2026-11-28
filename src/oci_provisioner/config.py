"""Strict TOML configuration; defaults cannot authorize a launch."""

import math
import tomllib
from pathlib import Path
from typing import Any

DEFAULTS: dict[str, dict[str, Any]] = {
    "oci": dict(
        region="ap-mumbai-1",
        tenancy_id="",
        compartment_id="",
        availability_domain="",
        image_id="",
        subnet_id="",
        ssh_public_key_file="",
    ),
    "instance": dict(
        name="ampere-a1-server",
        shape="VM.Standard.A1.Flex",
        ocpus=2,
        memory_gb=12,
        boot_volume_gb=50,
        boot_volume_vpus_per_gb=10,
        assign_public_ip=True,
    ),
    "safety": dict(
        dry_run=True,
        allow_live_provisioning=False,
        free_tier_acknowledged=False,
        allow_paid_resources=False,
        max_ocpus=2,
        max_memory_gb=12,
        max_total_storage_gb=200,
    ),
    "retry": dict(minimum_seconds=300, maximum_seconds=600),
    "telegram": dict(enabled=False, notify_on_pause=False),
    "logging": dict(level="INFO"),
}


def load(path: Path) -> dict[str, dict[str, Any]]:
    with path.open("rb") as handle:
        raw = tomllib.load(handle)
    if raw.keys() - DEFAULTS.keys():
        raise ValueError("Unknown configuration section")
    result = {}
    for section, defaults in DEFAULTS.items():
        values = raw.get(section, {})
        if values.keys() - defaults.keys():
            raise ValueError(f"Unknown option in {section}")
        result[section] = defaults | values
        for key, default in defaults.items():
            value = result[section][key]
            if type(value) is not type(default):
                raise ValueError(f"Invalid type: {section}.{key}")
            if type(value) is int and (not math.isfinite(value) or value <= 0):
                raise ValueError(f"Expected positive number: {section}.{key}")
    if not isinstance(result["instance"]["name"], str) or not result["instance"]["name"].strip():
        raise ValueError("Instance name must not be blank")
    if result["instance"]["boot_volume_gb"] < 50:
        raise ValueError("Boot volume must be at least 50 GB")
    if result["instance"]["boot_volume_vpus_per_gb"] not in {
        10,
        20,
        30,
        40,
        50,
        60,
        70,
        80,
        90,
        100,
        110,
        120,
    }:
        raise ValueError("Unsupported boot volume performance")
    if result["instance"]["shape"] != "VM.Standard.A1.Flex":
        raise ValueError("Only A1 Flex supported")
    if not 300 <= result["retry"]["minimum_seconds"] <= result["retry"]["maximum_seconds"]:
        raise ValueError("Retry intervals must be at least 300 seconds")
    if result["logging"]["level"] not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        raise ValueError("Invalid logging level")
    return result
