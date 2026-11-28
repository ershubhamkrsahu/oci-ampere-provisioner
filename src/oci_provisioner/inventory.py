"""Regional inventory across every compartment; errors are never treated as zero usage."""

from typing import Any

from .discovery import all_results


def inventory(clients: Any, tenancy_id: str) -> dict[str, Any]:
    if not tenancy_id:
        raise ValueError("Tenancy ID required for inventory")
    compartments = all_results(
        clients.identity.list_compartments,
        compartment_id=tenancy_id,
        compartment_id_in_subtree=True,
        access_level="ANY",
    )
    identifiers = {tenancy_id} | {x.id for x in compartments if x.lifecycle_state != "DELETED"}
    domains = clients.identity.list_availability_domains(tenancy_id).data
    if not domains:
        raise ValueError("Availability domains could not be verified")
    instances, volumes = [], []
    for identifier in sorted(identifiers):
        instances.extend(all_results(clients.compute.list_instances, compartment_id=identifier))
        volumes.extend(all_results(clients.block.list_volumes, compartment_id=identifier))
        for domain in domains:
            volumes.extend(
                all_results(
                    clients.block.list_boot_volumes,
                    compartment_id=identifier,
                    availability_domain=domain.name,
                )
            )
    active = [x for x in instances if x.lifecycle_state != "TERMINATED"]
    storage = sum(x.size_in_gbs for x in volumes if x.lifecycle_state != "TERMINATED")
    ampere = [x for x in active if x.shape == "VM.Standard.A1.Flex"]
    return {
        "instances": active,
        "storage_gb": storage,
        "ocpus": sum(x.shape_config.ocpus for x in ampere),
        "memory_gb": sum(x.shape_config.memory_in_gbs for x in ampere),
        "compartments_checked": len(identifiers),
    }
