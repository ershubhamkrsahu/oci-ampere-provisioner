"""One submission per invocation; uncertain outcomes retain their token."""

import logging
import time
import uuid
from typing import Any

import oci

from .exceptions import Failure, classify
from .reconcile import REQUEST_TAG
from .safety import check


def provision(clients: Any, config: dict[str, Any], store: Any) -> dict[str, Any]:
    with store.lock():
        state = store.read()
        if state["status"] not in {"IDLE", "CAPACITY_UNAVAILABLE"}:
            return state
        if config["safety"]["dry_run"] or not config["safety"]["allow_live_provisioning"]:
            return {"status": "DRY_RUN", "instance": config["instance"]}
        if time.time() < state.get("next_attempt_at", 0):
            return state
        try:
            key = check(clients, config)
        except Exception:
            state.update(
                status="PAUSED", reason="Preflight failed; review configuration and discovery"
            )
            store.write(state)
            raise
        m = oci.core.models
        scope, target = config["oci"], config["instance"]
        token = str(uuid.uuid4())
        details = m.LaunchInstanceDetails(
            freeform_tags={REQUEST_TAG: token},
            availability_domain=scope["availability_domain"],
            compartment_id=scope["compartment_id"],
            display_name=target["name"],
            shape=target["shape"],
            shape_config=m.LaunchInstanceShapeConfigDetails(
                ocpus=target["ocpus"], memory_in_gbs=target["memory_gb"]
            ),
            source_details=m.InstanceSourceViaImageDetails(
                source_type="image",
                image_id=scope["image_id"],
                boot_volume_size_in_gbs=target["boot_volume_gb"],
                boot_volume_vpus_per_gb=target["boot_volume_vpus_per_gb"],
            ),
            create_vnic_details=m.CreateVnicDetails(
                subnet_id=scope["subnet_id"], assign_public_ip=target["assign_public_ip"]
            ),
            metadata={"ssh_authorized_keys": key},
        )
        state = dict(
            status="REQUEST_PENDING",
            token=token,
            submitted_at=time.time(),
            compartment_id=scope["compartment_id"],
            region=scope["region"],
            assign_public_ip=target["assign_public_ip"],
        )
        store.write(state)
        logging.getLogger(__name__).info("launch_submission")
        try:
            instance = clients.compute.launch_instance(
                details,
                opc_retry_token=state["token"],
                retry_strategy=oci.retry.NoneRetryStrategy(),
            ).data
        except Exception as error:
            failure = classify(error)
            logging.getLogger(__name__).warning("launch_" + failure.value)
            state.update(
                status="CAPACITY_UNAVAILABLE" if failure == Failure.CAPACITY else "PAUSED",
                reason=failure.value,
            )
            if failure == Failure.CAPACITY:
                state["next_attempt_at"] = time.time() + config["retry"]["minimum_seconds"]
            # Throttling pauses indefinitely: no retry can violate Retry-After.
            # Unknown failures retain the token, including connection timeouts.
            store.write(state)
            return state
        state.update(status="REQUEST_ACCEPTED", instance_id=instance.id)
        logging.getLogger(__name__).info("launch_accepted")
        store.write(state)
        return state
