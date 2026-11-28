"""Fail closed: this release cannot attest tenancy-wide billing eligibility."""

from pathlib import Path
from typing import Any

from .discovery import discover
from .inventory import inventory


def check(clients: Any, config: dict[str, Any]) -> str:
    safety, target, scope = config["safety"], config["instance"], config["oci"]
    if not safety["free_tier_acknowledged"]:
        raise ValueError("Explicit resource-limit acknowledgement required")
    if (
        target["ocpus"] > safety["max_ocpus"]
        or target["memory_gb"] > safety["max_memory_gb"]
        or target["boot_volume_gb"] > safety["max_total_storage_gb"]
    ):
        raise ValueError("Configured allowance exceeded")
    if not safety["allow_paid_resources"]:
        raise ValueError("Tenancy-wide billing eligibility cannot be verified; launch blocked")
    if any(
        not scope[key]
        for key in (
            "region",
            "tenancy_id",
            "compartment_id",
            "availability_domain",
            "image_id",
            "subnet_id",
            "ssh_public_key_file",
        )
    ):
        raise ValueError("Explicit resource selection and SSH public key required")
    key = Path(scope["ssh_public_key_file"]).read_text().strip()
    if not key.startswith(("ssh-ed25519 ", "ssh-rsa ", "ecdsa-sha2-")) or "PRIVATE KEY" in key:
        raise ValueError("Expected SSH public key")
    usage = inventory(clients, scope["tenancy_id"])
    if (
        usage["ocpus"] + target["ocpus"] > safety["max_ocpus"]
        or usage["memory_gb"] + target["memory_gb"] > safety["max_memory_gb"]
        or usage["storage_gb"] + target["boot_volume_gb"] > safety["max_total_storage_gb"]
    ):
        raise ValueError("Regional tenancy inventory exceeds configured allowance")
    if any(x.shape == target["shape"] for x in usage["instances"]):
        raise ValueError("Existing A1 instance in regional tenancy inventory")
    found = discover(clients, config)
    shape = next((x for x in found["shapes"] if x.shape == target["shape"]), None)
    if shape is None or not shape.is_flexible:
        raise ValueError("A1 Flex shape unavailable in configured availability domain")
    if not shape.ocpu_options.min <= target["ocpus"] <= shape.ocpu_options.max:
        raise ValueError("OCPU count outside shape limits")
    memory = shape.memory_options
    if not (
        memory.min_in_g_bs <= target["memory_gb"] <= memory.max_in_g_bs
        and memory.min_per_ocpu_in_gbs
        <= target["memory_gb"] / target["ocpus"]
        <= memory.max_per_ocpu_in_gbs
    ):
        raise ValueError("Memory outside shape limits")
    if any(
        x.shape == target["shape"] and x.lifecycle_state != "TERMINATED" for x in found["instances"]
    ):
        raise ValueError("Existing A1 instance in target compartment")
    if not any(
        x.id == scope["image_id"]
        and x.operating_system_version.startswith("24.04")
        and "aarch64" in x.display_name.lower()
        and "minimal" in x.display_name.lower()
        for x in found["images"]
    ):
        raise ValueError("Image must be compatible Ubuntu 24.04 Minimal aarch64")
    subnet = next((x for x in found["subnets"] if x.id == scope["subnet_id"]), None)
    if (
        subnet is None
        or subnet.lifecycle_state != "AVAILABLE"
        or subnet.availability_domain not in (None, scope["availability_domain"])
    ):
        raise ValueError("Subnet unavailable or incompatible")
    if target["assign_public_ip"] and subnet.prohibit_public_ip_on_vnic:
        raise ValueError("Subnet prohibits public IP")
    return key
