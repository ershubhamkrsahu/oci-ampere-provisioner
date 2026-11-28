import io
import json
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import oci
import pytest

from oci_provisioner.config import load
from oci_provisioner.exceptions import Failure, classify
from oci_provisioner.metadata import get_metadata
from oci_provisioner.notifier import notify, telegram
from oci_provisioner.safety import check
from oci_provisioner.state import Store


@pytest.mark.parametrize(
    "missing", [None, "id", "compartmentId", "tenantId", "region", "availabilityDomain", "shape"]
)
def test_metadata(missing):
    data = {
        key: "synthetic"
        for key in ("id", "compartmentId", "tenantId", "region", "availabilityDomain", "shape")
    }
    if missing:
        del data[missing]
    opener = Mock(side_effect=lambda *a, **k: io.BytesIO(json.dumps(data).encode()))
    if missing:
        with pytest.raises(ValueError):
            get_metadata(opener)
    else:
        assert get_metadata(opener)["id"] == "synthetic"
        assert opener.call_args.kwargs["timeout"] == 10
        assert opener.call_args.args[0].get_header("Authorization") == "Bearer Oracle"


def test_metadata_timeout():
    with pytest.raises(TimeoutError):
        get_metadata(Mock(side_effect=TimeoutError))


@pytest.mark.parametrize(
    "text",
    [
        "[unknown]\na=1",
        "[instance]\nocpus=0",
        "[instance]\nocpus=true",
        '[instance]\nshape="other"',
        "[retry]\nminimum_seconds=1",
        '[oci]\nunknown=""',
    ],
)
def test_invalid_config(tmp_path, text):
    path = tmp_path / "config.toml"
    path.write_text(text)
    with pytest.raises(ValueError):
        load(path)


@pytest.mark.parametrize(
    "status,code,expected",
    [
        (401, "NotAuthenticated", Failure.AUTHORIZATION),
        (400, "LimitExceeded", Failure.LIMIT),
        (400, "QuotaExceeded", Failure.QUOTA),
        (429, "TooManyRequests", Failure.THROTTLED),
        (400, "InvalidParameter", Failure.CONFIGURATION),
        (503, "Unavailable", Failure.AMBIGUOUS),
    ],
)
def test_classification(status, code, expected):
    assert classify(oci.exceptions.ServiceError(status, code, {}, "synthetic")) == expected


@pytest.fixture
def config():
    return load(Path("config/config.example.toml"))


@pytest.mark.parametrize(
    "mutation,match",
    [
        ({}, "acknowledgement"),
        ({"free_tier_acknowledged": True}, "billing"),
        ({"free_tier_acknowledged": True, "max_ocpus": 1}, "allowance"),
        ({"free_tier_acknowledged": True, "allow_paid_resources": True}, "selection"),
    ],
)
def test_preflight_policy(config, mutation, match):
    config["safety"].update(mutation)
    with pytest.raises(ValueError, match=match):
        check(Mock(), config)


@pytest.mark.parametrize(
    "lifecycle,expected",
    [
        ("PROVISIONING", "WAITING_FOR_INSTANCE"),
        ("TERMINATED", "PAUSED"),
        ("FAILED", "PAUSED"),
        ("STOPPED", "PAUSED"),
        ("RUNNING", "NOTIFIED"),
    ],
)
def test_notifications(tmp_path, config, lifecycle, expected):
    store = Store(tmp_path)
    store.write({"status": "REQUEST_ACCEPTED", "instance_id": "synthetic"})
    clients = Mock()
    clients.compute.get_instance.return_value.data = NS(
        id="synthetic",
        compartment_id="synthetic",
        lifecycle_state=lifecycle,
        display_name="test",
        shape="VM.Standard.A1.Flex",
        shape_config=NS(ocpus=2, memory_in_gbs=12),
    )
    clients.network.get_vnic.return_value.data.public_ip = "192.0.2.1"
    with (
        patch(
            "oci_provisioner.notifier.all_results",
            return_value=[NS(lifecycle_state="ATTACHED", vnic_id="synthetic")],
        ),
        patch("oci_provisioner.notifier.telegram") as send,
    ):
        assert notify(clients, config, store, {"chat_id": 1})["status"] == expected
        if expected == "NOTIFIED":
            assert "ssh ubuntu@192.0.2.1" in send.call_args.args[2]["text"]
            notify(clients, config, store, {"chat_id": 1})
            send.assert_called_once()
        else:
            send.assert_not_called()


@pytest.mark.parametrize("response", [{"ok": True, "result": {"message_id": 1}}, {"ok": False}])
def test_telegram_response(response):
    with patch("requests.post", return_value=Mock(json=Mock(return_value=response))):
        if response["ok"]:
            assert telegram({"token": "synthetic"}, "getMe") == response["result"]
        else:
            with pytest.raises(RuntimeError):
                telegram({"token": "synthetic"}, "getMe")


@pytest.mark.parametrize("command", ["validate", "plan", "status", "provision", "notify"])
def test_offline_cli(tmp_path, command, capsys):
    from oci_provisioner.cli import main

    with (
        patch(
            "sys.argv",
            [
                "oci-provisioner",
                "--config",
                "config/config.example.toml",
                "--state",
                str(tmp_path),
                command,
            ],
        ),
        patch("oci_provisioner.cli.create") as factory,
    ):
        main()
        factory.assert_not_called()
    if command != "notify":
        assert json.loads(capsys.readouterr().out)


def test_cli_bad_config(tmp_path):
    from oci_provisioner.cli import main

    with (
        patch("sys.argv", ["oci-provisioner", "--config", str(tmp_path / "absent"), "validate"]),
        pytest.raises(SystemExit) as error,
    ):
        main()
    assert error.value.code == 1


@pytest.mark.parametrize(
    "case", ["valid", "existing", "terminated", "image", "subnet", "private", "key"]
)
def test_resource_preflight(tmp_path, config, case):
    config["safety"].update(free_tier_acknowledged=True, allow_paid_resources=True)
    key = tmp_path / "public"
    key.write_text("PRIVATE KEY" if case == "key" else "ssh-ed25519 synthetic")
    config["oci"].update(
        compartment_id="synthetic",
        tenancy_id="synthetic",
        availability_domain="AD-1",
        image_id="image",
        subnet_id="subnet",
        ssh_public_key_file=str(key),
    )
    resources = dict(
        instances=[],
        shapes=[
            NS(
                shape="VM.Standard.A1.Flex",
                is_flexible=True,
                ocpu_options=NS(min=1, max=80),
                memory_options=NS(
                    min_in_g_bs=1, max_in_g_bs=512, min_per_ocpu_in_gbs=1, max_per_ocpu_in_gbs=64
                ),
            )
        ],
        images=[
            NS(id="image", operating_system_version="24.04", display_name="Ubuntu-Minimal-aarch64")
        ],
        subnets=[
            NS(
                id="subnet",
                lifecycle_state="AVAILABLE",
                availability_domain=None,
                prohibit_public_ip_on_vnic=False,
            )
        ],
    )
    if case in ("existing", "terminated"):
        resources["instances"] = [
            NS(
                shape="VM.Standard.A1.Flex",
                lifecycle_state="TERMINATED" if case == "terminated" else "STOPPED",
            )
        ]
    if case == "image":
        resources["images"][0].display_name = "Ubuntu-amd64"
    if case == "subnet":
        resources["subnets"][0].availability_domain = "AD-2"
    if case == "private":
        resources["subnets"][0].prohibit_public_ip_on_vnic = True
    with (
        patch("oci_provisioner.safety.discover", return_value=resources),
        patch(
            "oci_provisioner.safety.inventory",
            return_value=dict(instances=[], ocpus=0, memory_gb=0, storage_gb=50),
        ),
    ):
        if case in ("valid", "terminated"):
            assert check(Mock(), config) == "ssh-ed25519 synthetic"
        else:
            with pytest.raises(ValueError):
                check(Mock(), config)


def test_discovery(config):
    from oci_provisioner.discovery import discover

    clients = Mock()
    clients.identity.list_availability_domains.return_value.data = ["AD-1"]
    with patch("oci.pagination.list_call_get_all_results", return_value=NS(data=[])) as pages:
        result = discover(clients, config)
    assert result["domains"] == ["AD-1"]
    assert pages.call_count == 4


def test_client_factory():
    from oci_provisioner.clients import create

    with (
        patch("oci.core.ComputeClient") as compute,
        patch("oci.core.VirtualNetworkClient"),
        patch("oci.core.BlockstorageClient"),
        patch("oci.identity.IdentityClient"),
        patch("oci.auth.signers.InstancePrincipalsSecurityTokenSigner") as signer,
    ):
        injected = object()
        create("ap-mumbai-1", signer=injected)
        signer.assert_not_called()
        assert compute.call_args.kwargs["signer"] is injected


def test_notification_missing_ip(tmp_path, config):
    store = Store(tmp_path)
    store.write({"status": "REQUEST_ACCEPTED", "instance_id": "synthetic"})
    clients = Mock()
    clients.compute.get_instance.return_value.data = NS(
        id="synthetic", compartment_id="synthetic", lifecycle_state="RUNNING"
    )
    with (
        patch("oci_provisioner.notifier.all_results", return_value=[]),
        patch("oci_provisioner.notifier.telegram") as send,
    ):
        assert notify(clients, config, store, {})["status"] == "RUNNING"
        send.assert_not_called()


def test_legacy_state(tmp_path):
    (tmp_path / "hold").write_text("synthetic")
    with pytest.raises(ValueError, match="Legacy"):
        Store(tmp_path).read()


def test_preflight_failure_persists_pause(tmp_path, config):
    from oci_provisioner.provisioner import provision

    config["safety"].update(dry_run=False, allow_live_provisioning=True)
    store = Store(tmp_path)
    with pytest.raises(ValueError):
        provision(Mock(), config, store)
    assert store.read()["status"] == "PAUSED"


def test_capacity_backoff(tmp_path, config):
    import time

    from oci_provisioner.provisioner import provision

    config["safety"].update(dry_run=False, allow_live_provisioning=True)
    store = Store(tmp_path)
    store.write({"status": "CAPACITY_UNAVAILABLE", "next_attempt_at": time.time() + 3600})
    clients = Mock()
    assert provision(clients, config, store)["status"] == "CAPACITY_UNAVAILABLE"
    clients.compute.launch_instance.assert_not_called()


def test_telegram_throttle_is_persisted(tmp_path, config):
    import time

    from oci_provisioner.notifier import TelegramError

    store = Store(tmp_path)
    store.write({"status": "REQUEST_ACCEPTED", "instance_id": "synthetic"})
    clients = Mock()
    clients.compute.get_instance.return_value.data = NS(
        id="synthetic",
        compartment_id="synthetic",
        lifecycle_state="RUNNING",
        display_name="test",
        shape="VM.Standard.A1.Flex",
        shape_config=NS(ocpus=2, memory_in_gbs=12),
    )
    config["instance"]["assign_public_ip"] = False
    with (
        patch("oci_provisioner.notifier.all_results", return_value=[]),
        patch("oci_provisioner.notifier.telegram", side_effect=TelegramError(600)) as send,
    ):
        assert notify(clients, config, store, {"chat_id": 1})["status"] == "RUNNING"
        assert store.read()["next_notification_at"] > time.time() + 590
        notify(clients, config, store, {"chat_id": 1})
        send.assert_called_once()


def test_telegram_server_retry_after():
    from oci_provisioner.notifier import TelegramError

    response = Mock(
        status_code=429, json=Mock(return_value={"ok": False, "parameters": {"retry_after": 600}})
    )
    with patch("requests.post", return_value=response), pytest.raises(TelegramError) as error:
        telegram({"token": "synthetic"}, "sendMessage")
    assert error.value.retry_after == 600


def test_json_logging(capsys):
    import logging

    from oci_provisioner.logging_config import configure

    configure("INFO")
    logging.getLogger("oci_provisioner.test").info("launch_capacity")
    assert json.loads(capsys.readouterr().err) == {"level": "INFO", "event": "launch_capacity"}


def test_pause_notification_once(tmp_path, config):
    store = Store(tmp_path)
    store.write({"status": "PAUSED", "reason": "ambiguous"})
    config["telegram"]["notify_on_pause"] = True
    with patch("oci_provisioner.notifier.telegram") as send:
        notify(Mock(), config, store, {"chat_id": 1})
        notify(Mock(), config, store, {"chat_id": 1})
        send.assert_called_once()
    assert store.read()["status"] == "PAUSED"
