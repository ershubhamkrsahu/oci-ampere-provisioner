# OCI Ampere Provisioner

Conservative, timer-driven OCI A1 provisioning using Instance Principals.

**Development preview — not ready for production deployment.** The original deployment described by the owner verified authentication, discovery, capacity rejection, randomized scheduling and separate Telegram connectivity. This reconstruction has only been tested with mocks. Successful acquisition and end-to-end notification remain unverified.

## Local installation

```sh
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
cp config/config.example.toml config.local.toml
.venv/bin/oci-provisioner validate
.venv/bin/oci-provisioner plan
.venv/bin/pytest --cov=oci_provisioner
```

Python 3.11+ is required. Runtime dependencies are OCI 2.193.0 and requests 2.32.5. Development dependencies are not yet locked.

## Safety model

Defaults are dry-run. A live request additionally requires `allow_live_provisioning=true`, `dry_run=false`, resource acknowledgement, explicit resource IDs and a public SSH key file. The current implementation inventories all compartments in the selected region but cannot establish historical billing or free-tier eligibility and therefore blocks the default `allow_paid_resources=false` policy. Opting into paid resources is a local policy decision, never a billing guarantee. Do not enable live operation until the remaining review items below are resolved.

A Linux flock serializes state mutations. State is atomically replaced and fsynced, with directory mode 0700 and file mode 0600. The request UUID is saved before submission. Only explicit host-capacity rejection permits a later new attempt. All other submission errors pause. No resources are deleted or automatically replaced.

```mermaid
flowchart TD
    Timer --> Preflight
    Preflight --> Pending[Persist request token]
    Pending --> Launch
    Launch -->|Capacity rejection| Wait
    Launch -->|Accepted| Accepted[Persist instance ID]
    Launch -->|Uncertain or unsafe| Paused
    Accepted --> Poll
    Poll -->|RUNNING| Telegram
    Telegram --> Notified
```

## Commands

`validate` checks TOML types and local limits. `plan` prints configuration without an API call. `discover` lists the configured compartment's resources. `provision` performs one controlled attempt. `status` prints persistent state. `notify` polls accepted instances and sends Telegram notification when ready. `telegram setup` validates a bot and requires selection of a private chat from updates; `telegram test` sends a test message. `reconcile` recovers a unique instance matching the persisted request tag in the original compartment. It never clears uncertainty when no match is found.

Configuration and state paths can be supplied before the command using `--config` and `--state`. Discovery output contains infrastructure identifiers; treat it as private. Never copy an SSH private key to the provisioner.

## Recovery

Stop scheduling before any recovery. Preserve the entire state directory, especially tokens and submission times. An absent instance in a list response is not proof that a timed-out request failed. Consult OCI audit/request records and support when necessary. Never delete pending markers or issue a fresh token to bypass uncertainty. OCI retry tokens expire after 24 hours and can be invalidated earlier; expiration does not prove the original request failed. There is intentionally no reset command.

Telegram may deliver a message before a local crash prevents recording success. Exactly-once delivery cannot be guaranteed. Bots do not automatically reply to messages. Send a private message first; an empty getUpdates response may mean no updates, consumption by another client, or a configured webhook. This tool does not remove webhooks.

## Remaining acceptance work

- Verify regional inventory against a real tenancy and assess historical billing eligibility.
- Validate shape limits, networking and image compatibility comprehensively.
- Add optional pause notifications and operator-assisted recovery beyond request-tag matching.
- Complete type annotations and structured logging; expand branch and integration coverage.
- Implement and validate systemd templates, safe installers and uninstallers.
- Finish IAM, security, troubleshooting and deployment documentation.
- Add CI, dependency lock files, secret scanning and GitHub templates.
- Complete the requested eight milestone commits with genuine elapsed intervals.

No deployment commands are provided yet because deployment tooling is incomplete.

## References

Official sources reviewed on 2026-11-28:

- [Always Free resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)
- [OCI Compute SDK](https://docs.oracle.com/en-us/iaas/tools/python/latest/api/core/client/oci.core.ComputeClient.html)
- [OCI IAM permissions](https://docs.oracle.com/en-us/iaas/Content/Identity/Reference/corepolicyreference.htm)
- [Telegram Bot API](https://core.telegram.org/bots/api)
- [Python tomllib](https://docs.python.org/3/library/tomllib.html)
- [systemd timers](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html)

Always Free eligibility depends on tenancy, home region, existing consumption and resource configuration. Shape listings do not demonstrate physical capacity. Detailed current allowance verification remains part of the outstanding documentation work.

See [architecture](docs/architecture.md), [security](docs/security.md), and [recovery](docs/troubleshooting.md) for operational boundaries.
