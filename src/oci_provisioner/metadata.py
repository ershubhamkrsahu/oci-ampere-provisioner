"""IMDSv2 access; never emit the full response."""

import json
import urllib.request
from typing import Any


def get_metadata(opener: Any = None) -> dict[str, str]:
    opener = opener or urllib.request.build_opener(urllib.request.ProxyHandler({})).open
    request = urllib.request.Request(
        "http://169.254.169.254/opc/v2/instance/", headers={"Authorization": "Bearer Oracle"}
    )
    with opener(request, timeout=10) as response:
        raw = json.load(response)
    fields = ("id", "compartmentId", "tenantId", "region", "availabilityDomain", "shape")
    if any(not isinstance(raw.get(key), str) or not raw[key] for key in fields):
        raise ValueError("Required IMDSv2 fields missing")
    return {key: raw[key] for key in fields} | {
        "ssh_authorized_keys": raw.get("metadata", {}).get("ssh_authorized_keys", "")
    }
