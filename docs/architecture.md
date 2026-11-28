# Architecture

The package uses independent provisioning and notification invocations. Scheduling belongs to systemd, not a resident Python loop. A shared local flock serializes state mutations. This avoids a database and keeps idle memory use near zero between invocations.

The CLI handles input/output; config validates TOML; clients creates Instance Principal SDK clients; discovery and inventory are read-only; safety gates launch; provisioner owns submission; reconcile associates tagged requests with instances; notifier owns lifecycle polling and delivery. Store owns atomic filesystem persistence.

State transitions:

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> REQUEST_PENDING: checks pass / persist UUID
    REQUEST_PENDING --> CAPACITY_UNAVAILABLE: explicit capacity error
    CAPACITY_UNAVAILABLE --> REQUEST_PENDING: timer / recheck
    REQUEST_PENDING --> REQUEST_ACCEPTED: response or tag reconciliation
    REQUEST_PENDING --> PAUSED: unsafe or uncertain failure
    REQUEST_ACCEPTED --> WAITING_FOR_INSTANCE: not yet running
    WAITING_FOR_INSTANCE --> RUNNING
    RUNNING --> NOTIFIED: Telegram accepted
    WAITING_FOR_INSTANCE --> PAUSED: terminal/stopped
```

The request journal is fsynced before the main pending state. A crash between those writes causes a token mismatch and blocks launches; it does not silently resume the previous capacity retry.

A crash after submission can leave REQUEST_PENDING even if OCI created the instance. The freeform request tag is part of the launch request, and its UUID and original compartment are stored before submission. Reconciliation finds the tag in that compartment, including terminated instances. Zero matches never clears the marker. Multiple matches pause. Tags are evidence within a trusted tenancy, not cryptographic proof; restrict who may edit them.

Inventory enumerates all compartments using `access_level=ANY`, then queries compute, block volumes and boot volumes in every availability domain of the configured region. A permission failure aborts preflight. Stopped instances and detached volumes still count. It is a snapshot, not a reservation: other users can create resources concurrently. It does not establish historical monthly billing or usage in other regions, so the no-paid-resources policy continues to fail closed.

No replacement or deletion workflow is implemented. Notification retries cannot cause launch attempts. A Telegram delivery followed by a crash before state persistence can result in duplicate delivery.
