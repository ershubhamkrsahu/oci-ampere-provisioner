#!/usr/bin/env bash
set -euo pipefail
systemctl list-timers --all --no-pager oci-provisioner.timer oci-notifier.timer
journalctl -u oci-provisioner.service -u oci-notifier.service -n 30 --no-pager
