"""Read-only, paginated resource inspection."""

from typing import Any

import oci


def all_results(method: Any, **kwargs: Any) -> list[Any]:
    return oci.pagination.list_call_get_all_results(method, **kwargs).data


def discover(clients: Any, config: dict[str, Any]) -> dict[str, Any]:
    scope = config["oci"]
    compartment = scope["compartment_id"]
    return dict(
        domains=clients.identity.list_availability_domains(compartment).data,
        shapes=all_results(
            clients.compute.list_shapes,
            compartment_id=compartment,
            availability_domain=scope["availability_domain"] or None,
        ),
        images=all_results(
            clients.compute.list_images,
            compartment_id=compartment,
            operating_system="Canonical Ubuntu",
            shape="VM.Standard.A1.Flex",
            sort_by="TIMECREATED",
            sort_order="DESC",
        ),
        subnets=all_results(clients.network.list_subnets, compartment_id=compartment),
        instances=all_results(clients.compute.list_instances, compartment_id=compartment),
    )
