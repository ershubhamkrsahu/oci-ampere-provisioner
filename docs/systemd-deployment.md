# systemd deployment

The distributable units contain placeholders. `scripts/render_units.py` renders absolute paths, the invoking user, and TOML retry settings. Paths with spaces or systemd expansion characters are rejected. Reinstall after changing retry bounds; Python enforces the minimum independently.

The provisioner runs as a oneshot with a five-minute minimum inactivity delay and up to five additional minutes of jitter by default. Runtime adds to the interval between starts. Notification uses a separate minutely oneshot. Completed states become harmless no-ops; systemd need not inspect JSON markers.

Install as the intended service account after creating a virtual environment and reviewing the scripts:

```sh
bash scripts/install.sh
```

This installs units but disables both timers. It does not create swap, edit fstab, start cloud operations or change IAM. Configuration and state survive repeated installation. Do not reinstall while a oneshot is active; stop timers and wait for running operations first.

After reviewing live configuration, IAM, resource selection, paid-resource acknowledgement and current state:

```sh
.venv/bin/oci-provisioner validate
.venv/bin/oci-provisioner plan
.venv/bin/oci-provisioner discover
sudo systemctl enable --now oci-provisioner.timer
sudo systemctl enable --now oci-notifier.timer
systemctl list-timers --all --no-pager
journalctl -u oci-provisioner.service -f
journalctl -u oci-notifier.service -n 30 --no-pager
```

`validate` checks configuration syntax; it is not proof of free eligibility or successful preflight. Enabling a timer authorizes scheduled execution using the configured live gates. Keep dry-run enabled until you intend to permit launches.

An inactive oneshot and `Deactivated successfully` are normal after completion. `TimeoutStartSec` can interrupt a request; the pending token survives and blocks additional creation. Inspect/reconcile it before any manual recovery.

```sh
sudo systemctl disable --now oci-provisioner.timer oci-notifier.timer
bash scripts/uninstall.sh
```

Disabling a timer does not necessarily stop an already executing service. Uninstallation refuses to remove units while services are active and preserves all configuration, credentials, state, code and cloud resources. No purge option exists.
