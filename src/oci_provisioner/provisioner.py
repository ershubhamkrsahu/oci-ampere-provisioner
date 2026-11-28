"""One submission per invocation; uncertain outcomes retain their token."""

import time
import uuid

import oci

from .safety import check


def provision(clients, config, store):
    with store.lock():
        state = store.read()
        if state["status"] not in {"IDLE", "CAPACITY_UNAVAILABLE"}:
            return state
        if config["safety"]["dry_run"] or not config["safety"]["allow_live_provisioning"]:
            return {"status": "DRY_RUN", "instance": config["instance"]}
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
        details = m.LaunchInstanceDetails(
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
        state = dict(status="REQUEST_PENDING", token=str(uuid.uuid4()), submitted_at=time.time())
        store.write(state)
        try:
            instance = clients.compute.launch_instance(
                details,
                opc_retry_token=state["token"],
                retry_strategy=oci.retry.NoneRetryStrategy(),
            ).data
        except oci.exceptions.ServiceError as error:
            capacity = (
                error.status == 500
                and error.code == "InternalError"
                and "out of host capacity" in error.message.lower()
            )
            state.update(
                status="CAPACITY_UNAVAILABLE" if capacity else "PAUSED",
                reason="capacity"
                if capacity
                else f"OCI {error.status} {error.code}; manual reconciliation required",
            )
            store.write(state)
            return state
        except Exception:
            state.update(
                status="PAUSED", reason="Ambiguous outcome; reconcile before any further request"
            )
            store.write(state)
            return state
        state.update(status="REQUEST_ACCEPTED", instance_id=instance.id)
        store.write(state)
        return state
