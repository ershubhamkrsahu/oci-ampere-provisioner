# Security and operational boundaries

The process authenticates with OCI Instance Principals. Anyone able to execute code on the provisioner can potentially use its cloud permissions; limit SSH access and IAM privileges. Never copy API signing keys or SSH private keys onto the host for this application.

State and Telegram credentials belong in a dedicated directory owned by the service account (0700). Files are created with mode 0600. Do not share this directory across hosts or use network filesystems: locking and durability assume one local Linux filesystem. Do not run two installations against the same target with separate state directories.

Launch requests disable SDK retries. A durable request UUID is written before submission. Accepted and uncertain requests block new attempts. Confirmed capacity rejection allows a new attempt only after the configured minimum interval. Rate limiting pauses indefinitely rather than risking an early retry. Authentication, configuration, limit and quota failures also pause. None of these paths deletes a cloud resource.

HTTP errors are reduced to safe categories. Telegram URLs include the bot token and must never be copied into logs or bug reports. Do not enable HTTP wire-level debugging. Discovery and status output contain infrastructure identifiers; redact them before sharing. Repository ignore rules are defense in depth, not a substitute for inspecting staged diffs.

A separate request journal protects against accidental state-file loss. Token mismatches and symlinked state files fail closed. Do not manually reset state to IDLE after any submitted request.

The runtime has no billing authority. `allow_paid_resources` acknowledges potential charges; it cannot alter Oracle billing. The default policy blocks launches because current billing eligibility cannot be established. Configured maxima are local checks, not OCI quotas. Review consumption in the Console and use OCI compartment quotas where appropriate.

Before dependency updates, inspect changelogs, run tests and rebuild. A passing mocked test suite is not evidence of successful cloud provisioning. Report suspected vulnerabilities privately through the repository's security advisory feature when available; do not file public reports containing credentials. If a token is exposed, revoke it through BotFather and repeat setup.
