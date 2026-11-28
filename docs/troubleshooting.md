# Troubleshooting and recovery

First stop the provisioning timer and preserve state before changing anything. Inspect `oci-provisioner status` and the service journal privately; redact identifiers before sharing.

| Symptom | Diagnosis and safe response |
| --- | --- |
| Out of host capacity | Temporary physical capacity shortage. Wait for the controlled timer; listing a shape is not capacity evidence. |
| NotAuthorizedOrNotFound | Check dynamic-group instance match, policy scope, resource region and OCIDs. Authentication success does not prove authorization. Allow policy propagation before retrying read-only discovery. |
| LimitExceeded / QuotaExceeded | Inspect service limits and compartment quotas in the Console. Provisioning pauses; do not rotate accounts or regions to evade restrictions. |
| Rate limiting | The process pauses indefinitely. Observe Retry-After and OCI guidance before manual review. |
| Timeout / unexpected server response | Outcome may be ambiguous. Keep the UUID and use `reconcile`; do not issue a new token. |
| Stale hold / corrupted state | Preserve files. Legacy markers deliberately block operation. Recover from backups and OCI audit records, not by deleting the directory. |
| Invalid image | Select a compatible Ubuntu 24.04 Minimal aarch64 image explicitly. The image ID is never automatically selected for launch. |
| Invalid subnet | Check region, lifecycle, AD compatibility and public-IP policy. Public IP assignment alone does not prove routing or SSH reachability. |
| Missing public IP | Inspect attached VNICs, subnet policy and launch settings. Notification waits when public IP was requested; do not provision a replacement. |
| SSH banner exchange timeout | Inspect route tables, internet gateway, security lists/NSGs, sshd and memory pressure. Keep private keys on your workstation. Notification does not test SSH. |
| Memory pressure / missing swap | Run `free -h`, `swapon --show`, `df -h`, and inspect OOM events with `journalctl -k`. Add swap only after checking space and existing swap configuration. |
| Empty getUpdates | Send the bot a private message first; ensure another client has not consumed updates. A newly created bot does not automatically reply. |
| Telegram webhook conflict | getUpdates cannot be used while a webhook is configured. Review the bot's existing integration before explicitly removing its webhook yourself. |
| EOFError during setup | Run the installed CLI directly in a terminal, not through a Python heredoc which consumes stdin. |
| Failed notification | Fix credentials/network access and run notify again; RUNNING remains persisted. Do not clear the instance marker. |
| Timer active, service inactive | Oneshot services normally finish and become inactive. `Deactivated successfully` is normal. Check `systemctl list-timers --all`. |
| Pager confusion | Add `--no-pager` to systemctl/journalctl or press `q` to exit the pager. |

## Ambiguous request recovery

Disable scheduling, back up the state directory with permissions intact, and run `reconcile` using the same state path. It uses the original compartment and saved request tag. A unique match records the instance ID; a terminated match remains paused. No match is inconclusive, even after token expiry. OCI retry tokens expire after 24 hours and may be invalidated earlier. Expiry does not imply that no instance was created.

If tagging cannot resolve the request, inspect OCI Audit and work requests with an authorized operator, preserving request times and identifiers. Seek Oracle support if necessary. There is no automatic reset or token replay command. Manual state repair requires positive evidence of the original outcome; never delete a pending marker solely because a list operation returned nothing.
