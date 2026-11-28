"""Small command surface with no implicit live authorization."""

import argparse
import getpass
import json
from pathlib import Path
from typing import Any

import oci

from .clients import create
from .config import load
from .discovery import discover
from .logging_config import configure
from .notifier import notify, telegram
from .provisioner import provision
from .reconcile import reconcile
from .state import Store


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=Path("config.local.toml"))
    parser.add_argument("--state", type=Path, default=Path(".state"))
    parser.add_argument(
        "command",
        choices=[
            "validate",
            "plan",
            "status",
            "discover",
            "provision",
            "notify",
            "reconcile",
            "telegram",
        ],
    )
    parser.add_argument("action", nargs="?", choices=["setup", "test"])
    args = parser.parse_args()
    try:
        config = load(args.config)
        configure(config["logging"]["level"])
        store = Store(args.state)
        if args.command == "telegram":
            if args.action == "setup":
                credentials: dict[str, Any] = {"token": getpass.getpass("Bot token: ").strip()}
                telegram(credentials, "getMe")
                updates = telegram(credentials, "getUpdates")
                chats = {
                    u["message"]["chat"]["id"]
                    for u in updates
                    if u.get("message", {}).get("chat", {}).get("type") == "private"
                }
                print("Private chat IDs:", sorted(chats))
                chat = int(input("Select chat ID: "))
                if chat not in chats:
                    raise ValueError("Chat not present in updates; send the bot a message first")
                credentials["chat_id"] = chat
                with store.lock():
                    store.write(credentials, "telegram.json")
            elif args.action == "test":
                credentials = json.loads((args.state / "telegram.json").read_text())
                telegram(
                    credentials,
                    "sendMessage",
                    {
                        "chat_id": credentials["chat_id"],
                        "text": "OCI provisioner test notification",
                    },
                )
            else:
                raise ValueError("Specify setup or test")
            return
        if args.command in {"validate", "plan"}:
            result = config
        elif args.command == "status":
            result = store.read()
        elif args.command == "provision" and (
            config["safety"]["dry_run"] or not config["safety"]["allow_live_provisioning"]
        ):
            result = provision(None, config, store)
        elif args.command == "notify" and not config["telegram"]["enabled"]:
            return
        else:
            clients = create(config["oci"]["region"])
            if args.command == "reconcile":
                result = reconcile(clients, config, store)
            elif args.command == "discover":
                result = oci.util.to_dict(discover(clients, config))
            elif args.command == "provision":
                result = provision(clients, config, store)
            else:
                if not config["telegram"]["enabled"]:
                    return
                result = notify(
                    clients, config, store, json.loads((args.state / "telegram.json").read_text())
                )
        print(json.dumps(result, indent=2, default=str))
    except Exception as error:
        # SDK and HTTP exceptions may contain sensitive URLs or infrastructure data.
        parser.exit(
            1,
            f"Operation failed ({type(error).__name__}); inspect configuration/state and operational guide.\n",
        )
