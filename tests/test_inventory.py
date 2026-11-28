from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import pytest

from oci_provisioner.inventory import inventory
from oci_provisioner.reconcile import REQUEST_TAG, reconcile
from oci_provisioner.state import Store


def test_inventory_includes_root_children_and_detached_volumes():
    clients = Mock()
    clients.identity.list_availability_domains.return_value.data = [
        NS(name="AD-1"),
        NS(name="AD-2"),
    ]
    calls = []

    def pages(method, **kwargs):
        calls.append(kwargs)
        if method == clients.identity.list_compartments:
            return [NS(id="child", lifecycle_state="ACTIVE")]
        if method == clients.compute.list_instances:
            return [
                NS(
                    shape="VM.Standard.A1.Flex",
                    lifecycle_state="RUNNING",
                    shape_config=NS(ocpus=1, memory_in_gbs=6),
                )
            ]
        return [NS(size_in_gbs=50, lifecycle_state="AVAILABLE")]

    with patch("oci_provisioner.inventory.all_results", side_effect=pages):
        result = inventory(clients, "root")
    assert result["compartments_checked"] == 2
    assert result["storage_gb"] == 300
    assert result["ocpus"] == 2
    assert result["memory_gb"] == 12
    assert calls[0]["access_level"] == "ANY"
    assert {c["compartment_id"] for c in calls} == {"root", "child"}


def test_inventory_unknown_is_not_zero():
    with pytest.raises(ValueError):
        inventory(Mock(), "")
    with (
        patch("oci_provisioner.inventory.all_results", side_effect=PermissionError),
        pytest.raises(PermissionError),
    ):
        inventory(Mock(), "root")


@pytest.mark.parametrize(
    "count,lifecycle,status",
    [
        (0, "RUNNING", "PAUSED"),
        (1, "RUNNING", "REQUEST_ACCEPTED"),
        (1, "TERMINATED", "PAUSED"),
        (2, "RUNNING", "PAUSED"),
    ],
)
def test_reconcile_preserves_uncertainty(tmp_path, count, lifecycle, status):
    store = Store(tmp_path)
    store.write(dict(status="PAUSED", token="synthetic", compartment_id="original"))
    matches = [
        NS(id=f"synthetic-{i}", freeform_tags={REQUEST_TAG: "synthetic"}, lifecycle_state=lifecycle)
        for i in range(count)
    ]
    with patch("oci_provisioner.reconcile.all_results", return_value=matches) as listing:
        result = reconcile(Mock(), {}, store)
    assert result["status"] == status
    assert result["token"] == "synthetic"
    assert listing.call_args.kwargs["compartment_id"] == "original"
    assert ("instance_id" in result) == (count == 1)


def test_reconcile_no_request_and_legacy_pending(tmp_path):
    store = Store(tmp_path)
    assert reconcile(Mock(), {}, store)["status"] == "IDLE"
    store.write(dict(status="PAUSED", token="synthetic"))
    with pytest.raises(ValueError, match="original compartment"):
        reconcile(Mock(), {}, store)


def test_empty_domains_fail_closed():
    clients = Mock()
    clients.identity.list_availability_domains.return_value.data = []
    with patch("oci_provisioner.inventory.all_results", return_value=[]), pytest.raises(ValueError):
        inventory(clients, "root")
