"""Recover accepted instances by request tag; absence never clears uncertainty."""

from typing import Any

from .discovery import all_results
from .state import Store

REQUEST_TAG = "oci-ampere-provisioner-request"


def reconcile(clients: Any, config: dict, store: Store) -> dict:
    with store.lock():
        state = store.read()
        if state.get("region") and state["region"] != config["oci"]["region"]:
            raise ValueError("Use the original request region for reconciliation")
        if state.get("instance_id") or not state.get("token"):
            return state
        compartment = state.get("compartment_id")
        if not compartment:
            raise ValueError("Pending request lacks original compartment; manual audit required")
        instances = all_results(clients.compute.list_instances, compartment_id=compartment)
        matches = [
            x for x in instances if (x.freeform_tags or {}).get(REQUEST_TAG) == state["token"]
        ]
        if len(matches) == 1:
            state.update(
                instance_id=matches[0].id,
                status="REQUEST_ACCEPTED",
                reason="Recovered by request tag",
            )
            if matches[0].lifecycle_state in {"TERMINATED", "TERMINATING"}:
                state.update(
                    status="PAUSED", reason="Recovered instance terminated; replacement disabled"
                )
            store.write(state)
        elif len(matches) > 1:
            state.update(
                status="PAUSED", reason="Multiple request-tag matches; manual audit required"
            )
            store.write(state)
        return state
