import json
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from oci_provisioner.cli import main
from oci_provisioner.config import load


def argv(tmp_path, *command):
    return [
        "oci-provisioner",
        "--config",
        "config/config.example.toml",
        "--state",
        str(tmp_path),
        *command,
    ]


def test_setup_selects_private_chat_and_persists_credentials(tmp_path):
    updates = [
        {"message": {"chat": {"id": 1, "type": "private"}}},
        {"message": {"chat": {"id": 2, "type": "group"}}},
    ]
    with (
        patch("sys.argv", argv(tmp_path, "telegram", "setup")),
        patch("getpass.getpass", return_value="synthetic"),
        patch("builtins.input", return_value="1"),
        patch("oci_provisioner.cli.telegram", side_effect=[{}, updates]),
    ):
        main()
    path = tmp_path / "telegram.json"
    assert json.loads(path.read_text()) == {"token": "synthetic", "chat_id": 1}
    assert path.stat().st_mode & 0o777 == 0o600


def test_setup_rejects_unlisted_chat(tmp_path):
    with (
        patch("sys.argv", argv(tmp_path, "telegram", "setup")),
        patch("getpass.getpass", return_value="synthetic"),
        patch("builtins.input", return_value="9"),
        patch("oci_provisioner.cli.telegram", side_effect=[{}, []]),
        pytest.raises(SystemExit),
    ):
        main()
    assert not (tmp_path / "telegram.json").exists()


def test_explicit_telegram_test(tmp_path):
    (tmp_path / "telegram.json").write_text(json.dumps({"token": "synthetic", "chat_id": 1}))
    with (
        patch("sys.argv", argv(tmp_path, "telegram", "test")),
        patch("oci_provisioner.cli.telegram") as send,
    ):
        main()
        send.assert_called_once()


@pytest.mark.parametrize("command", ["discover", "reconcile", "provision", "notify"])
def test_cloud_commands_use_injected_clients(tmp_path, command):
    config = load(Path("config/config.example.toml"))
    config["safety"].update(dry_run=False, allow_live_provisioning=True)
    config["telegram"]["enabled"] = True
    (tmp_path / "telegram.json").write_text(json.dumps({"token": "synthetic", "chat_id": 1}))
    clients = Mock()
    with (
        patch("sys.argv", argv(tmp_path, command)),
        patch("oci_provisioner.cli.load", return_value=config),
        patch("oci_provisioner.cli.create", return_value=clients),
        patch("oci_provisioner.cli." + command, return_value={}) as operation,
    ):
        main()
        assert operation.call_args.args[0] is clients
