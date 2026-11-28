"""Telegram failures never authorize another instance."""

import requests

from .discovery import all_results


def telegram(credentials, method, payload=None):
    try:
        response = requests.post(
            f"https://api.telegram.org/bot{credentials['token']}/{method}",
            json=payload or {},
            timeout=15,
        )
        response.raise_for_status()
        result = response.json()
        if not result.get("ok"):
            raise ValueError("Telegram rejected request")
        return result["result"]
    except (requests.RequestException, ValueError, KeyError):
        raise RuntimeError("Telegram request failed; check connectivity and credentials") from None


def notify(clients, config, store, credentials):
    with store.lock():
        state = store.read()
        if state["status"] not in {"REQUEST_ACCEPTED", "WAITING_FOR_INSTANCE", "RUNNING"}:
            return state
        instance = clients.compute.get_instance(state["instance_id"]).data
        if instance.lifecycle_state in {"TERMINATED", "TERMINATING", "FAILED", "STOPPED"}:
            state.update(
                status="PAUSED",
                reason="Instance terminal or stopped; manual review required; no replacement",
            )
        elif instance.lifecycle_state != "RUNNING":
            state["status"] = "WAITING_FOR_INSTANCE"
        else:
            state["status"] = "RUNNING"
            store.write(state)
            ip = None
            for attachment in all_results(
                clients.compute.list_vnic_attachments,
                compartment_id=instance.compartment_id,
                instance_id=instance.id,
            ):
                if attachment.lifecycle_state == "ATTACHED":
                    ip = clients.network.get_vnic(attachment.vnic_id).data.public_ip
                    if ip:
                        break
            if config["instance"]["assign_public_ip"] and not ip:
                return state
            telegram(
                credentials,
                "sendMessage",
                {
                    "chat_id": credentials["chat_id"],
                    "text": f"AMPERE A1 SERVER ACQUIRED\nName: {instance.display_name}\nRegion: {config['oci']['region']}\nShape: {instance.shape}\nCPU: {instance.shape_config.ocpus} OCPUs\nRAM: {instance.shape_config.memory_in_gbs} GB\nStatus: RUNNING\nPublic IP: {ip or 'none'}\nSSH: {'ssh ubuntu@' + ip if ip else 'use private connectivity'}\nSSH connectivity not tested.\nFurther provisioning disabled.",
                },
            )
            state["status"] = "NOTIFIED"
        store.write(state)
        return state
