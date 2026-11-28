"""Telegram failures never authorize another instance."""

import time
from typing import Any

import requests

from .discovery import all_results


class TelegramError(RuntimeError):
    def __init__(self, retry_after: int = 60):
        super().__init__("Telegram request failed; check connectivity and credentials")
        self.retry_after = max(60, retry_after)


def telegram(credentials: dict[str, Any], method: str, payload: dict | None = None) -> Any:
    try:
        response = requests.post(
            f"https://api.telegram.org/bot{credentials['token']}/{method}",
            json=payload or {},
            timeout=15,
        )
        result = response.json()
        if response.status_code == 429:
            delay = result.get("parameters", {}).get("retry_after", 60)
            raise TelegramError(int(delay))
        response.raise_for_status()
        if not result.get("ok"):
            raise ValueError("Telegram rejected request")
        return result["result"]
    except (requests.RequestException, ValueError, KeyError):
        raise TelegramError() from None


def notify(
    clients: Any, config: dict[str, Any], store: Any, credentials: dict[str, Any]
) -> dict[str, Any]:
    with store.lock():
        state = store.read()
        if state.get("region") and state["region"] != config["oci"]["region"]:
            raise ValueError("Use the original request region for notification")
        if time.time() < state.get("next_notification_at", 0):
            return state
        if (
            state["status"] == "PAUSED"
            and config["telegram"]["notify_on_pause"]
            and not state.get("pause_notified")
        ):
            try:
                telegram(
                    credentials,
                    "sendMessage",
                    {
                        "chat_id": credentials["chat_id"],
                        "text": "OCI provisioning paused. Inspect local state and operational guide; no further launch requests will be submitted.",
                    },
                )
                state["pause_notified"] = True
            except TelegramError as error:
                state["next_notification_at"] = time.time() + error.retry_after
            store.write(state)
            return state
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
            if state.get("assign_public_ip", config["instance"]["assign_public_ip"]) and not ip:
                return state
            try:
                telegram(
                    credentials,
                    "sendMessage",
                    {
                        "chat_id": credentials["chat_id"],
                        "text": f"AMPERE A1 SERVER ACQUIRED\nName: {instance.display_name}\nRegion: {config['oci']['region']}\nShape: {instance.shape}\nCPU: {instance.shape_config.ocpus} OCPUs\nRAM: {instance.shape_config.memory_in_gbs} GB\nStatus: RUNNING\nPublic IP: {ip or 'none'}\nSSH: {'ssh ubuntu@' + ip if ip else 'use private connectivity'}\nSSH connectivity not tested.\nFurther provisioning disabled.",
                    },
                )
            except TelegramError as error:
                state["next_notification_at"] = time.time() + error.retry_after
                store.write(state)
                return state
            state["status"] = "NOTIFIED"
        store.write(state)
        return state
