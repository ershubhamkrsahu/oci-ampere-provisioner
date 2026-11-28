# OCI Ampere Provisioner

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue)](pyproject.toml)
[![License MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[CI workflow](.github/workflows/ci.yml)

A lightweight, conservative way to request an OCI Ampere A1 instance from an existing Ubuntu Micro server. Your laptop can be offline: systemd schedules independent provisioning and notification commands.

**Initial release candidate.** No successful live acquisition has been verified by this reconstruction. This is not a guarantee of capacity or free usage. The default configuration never launches an instance.

## Why

OCI can return `500 InternalError: Out of host capacity.` Repeated manual Console attempts are inconvenient. This project submits one controlled request per timer execution, waits after confirmed capacity rejection, and stops new launches after acceptance or uncertainty.

## Features

- Instance Principal authentication without private OCI API keys.
- TOML configuration and offline validation/planning.
- Read-only image, shape, AD, subnet and instance discovery.
- Regional inventory across all compartments, including detached boot/block volumes.
- Atomic persistent state, exclusive process locking and durable request UUIDs.
- Explicit live gates, duplicate checks and configurable resource ceilings.
- Request-tag reconciliation; absence never silently clears uncertainty.
- Independent Telegram notification with persisted throttling delays.
- Separate systemd oneshots, randomized provisioning schedule and safe lifecycle scripts.
- Mocked tests, Python 3.11/3.12 CI, linting, type checking and package verification.

## Architecture

```mermaid
flowchart TD
    Host[Ubuntu Micro] --> PT[Provisioning timer]
    PT --> P[Provisioning oneshot]
    P --> Checks[Configuration and safety checks]
    Checks --> OCI[OCI Compute API]
    OCI --> Result{Result}
    Result -->|Capacity rejection| Wait[Wait for next timer]
    Wait --> PT
    Result -->|Accepted| State[Persist instance ID]
    Result -->|Unsafe or uncertain| Pause[Pause]
    Host --> NT[Notification timer]
    NT --> Notify[Notification oneshot]
    State --> Notify
    Notify --> Telegram[Telegram Bot API]
```

```mermaid
flowchart LR
    Plan[Offline plan] --> Gates[Explicit live gates]
    Gates --> Inventory[Inventory and compatibility]
    Inventory --> Token[Persist request UUID]
    Token --> Launch[Single launch]
    Launch --> Accepted[Persist acceptance or failure]
```

```mermaid
flowchart TD
    Read[Read accepted instance] --> Running{RUNNING?}
    Running -->|Pending| Later[Next notification timer]
    Running -->|Terminal or stopped| Paused[Persist pause]
    Running -->|Yes| IP[Retrieve public IP]
    IP --> Send[Send Telegram message]
    Send -->|Accepted| Done[Persist NOTIFIED]
    Send -->|Failure| Backoff[Persist retry delay]
```

See [architecture and state transitions](docs/architecture.md).

## Quick start

From this checkout on Linux with Python 3.11+:

```sh
python3 -m venv .venv
.venv/bin/pip install --require-hashes -r requirements.lock
.venv/bin/pip install --no-deps .
cp -n config/config.example.toml config.local.toml
chmod 600 config.local.toml
.venv/bin/oci-provisioner validate
.venv/bin/oci-provisioner plan
.venv/bin/oci-provisioner provision
```

The last command is an offline dry-run with defaults. No repository destination has been published; obtain the checkout from your approved source. Follow the [empty-server installation guide](docs/installation.md) for SSH, system packages and optional swap.

## Configuration and commands

[Full configuration reference](docs/configuration.md) · [OCI setup and allowance review](docs/oracle-cloud-setup.md) · [IAM](docs/iam-configuration.md)

Target defaults: A1 Flex, 2 OCPUs, 12 GB memory, 50 GB boot disk, 10 VPUs/GB, public IP enabled, no explicit fault domain. Set resource IDs and SSH public key path explicitly. Discovery lists compatible images newest first; it never selects a live image for you.

| Command | Effect |
| --- | --- |
| `validate` | Local TOML validation; no cloud access |
| `plan` | Offline configuration preview |
| `discover` | Read-only resources in the target compartment |
| `provision` | Dry-run by default; one launch only when all gates pass |
| `status` | Persistent state, including capacity wait, pending, accepted, running, notified or paused |
| `reconcile` | Match the saved request tag in its original compartment |
| `notify` | Poll lifecycle and deliver enabled notifications |
| `telegram setup` | Interactive token validation and explicit private-chat selection |
| `telegram test` | Send an explicitly requested test message |

Use `--config PATH --state DIRECTORY` before the command. Keep state private and preserve it across reboots and upgrades.

Live operation requires `dry_run=false`, `allow_live_provisioning=true`, `free_tier_acknowledged=true` and `allow_paid_resources=true`. The last flag is necessary because this implementation cannot verify historical monthly billing or all free-tier entitlements. It is a local acceptance of possible charges, not an OCI billing setting. Resource inventory and ceilings still apply. Never assume the target compartment alone represents tenancy usage.

## Telegram and deployment

Follow [Telegram setup](docs/telegram-setup.md). Bots do not automatically reply to incoming messages. Credentials are stored privately, outside tracked configuration.

```sh
bash scripts/install.sh
```

The installer leaves timers disabled. After reviewing configuration, IAM and current state, explicitly enable scheduling:

```sh
sudo systemctl enable --now oci-provisioner.timer oci-notifier.timer
systemctl list-timers --all --no-pager
journalctl -u oci-provisioner.service -f
journalctl -u oci-notifier.service -n 30 --no-pager
```

Default provisioning delay is five minutes after completion plus zero to five minutes of random delay; runtime adds to start-to-start intervals. An inactive oneshot and `Deactivated successfully` are normal. See [systemd operations](docs/systemd-deployment.md).

```sh
sudo systemctl disable --now oci-provisioner.timer oci-notifier.timer
bash scripts/uninstall.sh
```

Uninstall preserves configuration, credentials, state and cloud resources.

## Safety and limitations

No automatic deletion, replacement, account rotation or parallel capacity hunting. Launch SDK retries are disabled. Only explicit host-capacity rejection permits another scheduled attempt; authorization, quota, limits, throttling and uncertain outcomes pause. Never clear an ambiguous marker merely because the retry token expired. Use [recovery procedures](docs/troubleshooting.md).

Inventory is a regional snapshot and can race with other actors. It does not certify zero cost or guarantee capacity. Use one provisioner/state directory per intended target. Local locks do not coordinate separate servers. The application does not configure networking or verify SSH connectivity. Telegram delivery cannot be absolutely exactly-once across a crash between sending and saving state.

Security practices and reporting: [SECURITY.md](SECURITY.md) and [security guide](docs/security.md).

## Verified behavior

The owner's original deployment verified authentication, discovery, capacity rejection, repeated randomized systemd execution and separate Telegram connectivity. Three attempts had approximately 7m53s and 5m50s between starts. [Historical example logs](examples/sample-logs.txt) are labeled accordingly.

This reconstruction uses synthetic tests. Successful live creation, the new instance's RUNNING transition, public IP retrieval and end-to-end success notification remain integration tests for a separately authorized deployment. No production screenshots or acquisition claims are supplied.

## Development

```sh
.venv/bin/pip install -e '.[dev]'
.venv/bin/ruff check src tests scripts
.venv/bin/ruff format --check src tests scripts
.venv/bin/mypy --ignore-missing-imports src/oci_provisioner
.venv/bin/pytest --cov=oci_provisioner --cov-report=term-missing --cov-fail-under=85
.venv/bin/python -m build
bash -n scripts/*.sh
shellcheck scripts/*.sh
.venv/bin/python scripts/scan_secrets.py
```

CI uses synthetic fixtures and no cloud credentials. [Development guide](docs/development.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md).

## Roadmap

- Authorized end-to-end OCI validation and Ubuntu service installation testing.
- Billing-aware eligibility evidence without implying a zero-cost guarantee.
- Stronger typed SDK interfaces and guided audit-assisted recovery.

Licensed under [MIT](LICENSE).
