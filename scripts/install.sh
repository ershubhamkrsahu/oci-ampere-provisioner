#!/usr/bin/env bash
set -euo pipefail
# Run as the intended unprivileged service account from a trusted checkout.
if [[ $(id -u) == 0 ]]; then
    echo 'Run as the service account; sudo is used only to install units.' >&2
    exit 1
fi
project_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$project_root"
sudo systemctl disable --now oci-provisioner.timer oci-notifier.timer 2>/dev/null || true
for timer in oci-provisioner.timer oci-notifier.timer; do
    if systemctl is-active --quiet "$timer"; then
        echo "Could not stop $timer; aborting." >&2
        exit 1
    fi
done
for service in oci-provisioner.service oci-notifier.service; do
    if systemctl is-active --quiet "$service"; then
        echo "Wait for $service to finish before installation." >&2
        exit 1
    fi
done
python3 -m venv .venv
.venv/bin/pip install --no-cache-dir --require-hashes -r requirements.lock
.venv/bin/pip install --no-cache-dir --no-deps .
if [[ ! -e config.local.toml ]]; then
    install -m 600 config/config.example.toml config.local.toml
fi
install -d -m 700 .state
unit_dir=$(mktemp -d)
trap 'rm -rf -- "$unit_dir"' EXIT
.venv/bin/python scripts/render_units.py --root "$project_root" --user "$(id -un)" --output "$unit_dir"
systemd-analyze verify "$unit_dir"/*.service "$unit_dir"/*.timer
sudo install -m 644 "$unit_dir"/* /etc/systemd/system/
sudo systemctl daemon-reload
echo 'Installed with timers disabled. Review configuration, IAM and state before enabling.'
