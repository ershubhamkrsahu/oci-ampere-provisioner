import json
from unittest.mock import Mock, patch

import oci
import pytest

from oci_provisioner.config import load
from oci_provisioner.notifier import telegram
from oci_provisioner.provisioner import provision
from oci_provisioner.state import Store


def test_config():
    from pathlib import Path

    assert load(Path("config/config.example.toml"))["safety"]["dry_run"]


def test_state(tmp_path):
    store = Store(tmp_path)
    assert store.read()["status"] == "IDLE"
    store.write({"status": "PAUSED"})
    assert store.read()["status"] == "PAUSED"
    assert (tmp_path / "state.json").stat().st_mode & 0o777 == 0o600
    with store.lock(), pytest.raises(BlockingIOError), Store(tmp_path).lock():
        pass
    (tmp_path / "state.json").write_text("{")
    with pytest.raises(ValueError):
        store.read()


def test_dry_run(tmp_path):
    clients = Mock()
    assert (
        provision(clients, {"safety": {"dry_run": True}, "instance": {}}, Store(tmp_path))["status"]
        == "DRY_RUN"
    )
    clients.compute.launch_instance.assert_not_called()


@pytest.mark.parametrize(
    "outcome,status",
    [
        (TimeoutError(), "PAUSED"),
        (
            oci.exceptions.ServiceError(500, "InternalError", {}, "Out of host capacity."),
            "CAPACITY_UNAVAILABLE",
        ),
        (oci.exceptions.ServiceError(429, "TooManyRequests", {}, "slow down"), "PAUSED"),
        (oci.exceptions.ServiceError(403, "NotAuthorized", {}, "denied"), "PAUSED"),
        (oci.exceptions.ServiceError(400, "QuotaExceeded", {}, "quota"), "PAUSED"),
        (None, "REQUEST_ACCEPTED"),
    ],
)
def test_launch(tmp_path, outcome, status):
    from pathlib import Path

    config = load(Path("config/config.example.toml"))
    config["safety"].update(dry_run=False, allow_live_provisioning=True)
    store = Store(tmp_path)
    clients = Mock()

    def launch(*args, **kwargs):
        assert store.read()["token"] == kwargs["opc_retry_token"]
        assert store.read()["status"] == "REQUEST_PENDING"
        if outcome:
            raise outcome
        return Mock(data=Mock(id="synthetic-instance"))

    clients.compute.launch_instance.side_effect = launch
    with patch("oci_provisioner.provisioner.check", return_value="ssh-ed25519 synthetic"):
        assert provision(clients, config, store)["status"] == status
        if status != "CAPACITY_UNAVAILABLE":
            provision(clients, config, store)
            assert clients.compute.launch_instance.call_count == 1


def test_redaction():
    import requests

    with patch("requests.post", side_effect=requests.ConnectionError("secret-token")):
        with pytest.raises(RuntimeError, match="Telegram request failed") as error:
            telegram({"token": "secret-token"}, "getMe")
        assert "secret-token" not in str(error.value)


def test_invalid_state(tmp_path):
    store = Store(tmp_path)
    for data in [{"status": "UNKNOWN"}, {"status": "REQUEST_PENDING"}, {"status": "RUNNING"}]:
        (tmp_path / "state.json").write_text(json.dumps(data))
        with pytest.raises(ValueError):
            store.read()
