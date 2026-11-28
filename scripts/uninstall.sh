#!/usr/bin/env bash
set -euo pipefail
sudo systemctl disable --now oci-provisioner.timer oci-notifier.timer 2>/dev/null || true
# Allow an active oneshot to finish before removing its units.
for service in oci-provisioner.service oci-notifier.service; do
    if systemctl is-active --quiet "$service"; then
        echo "Wait for $service to finish, then rerun uninstall." >&2
        exit 1
    fi
done
sudo rm -f /etc/systemd/system/oci-provisioner.service /etc/systemd/system/oci-provisioner.timer /etc/systemd/system/oci-notifier.service /etc/systemd/system/oci-notifier.timer
sudo systemctl daemon-reload
echo 'Units removed. Repository, configuration, credentials, state and cloud resources preserved.'
