# Configuration reference

Copy `config/config.example.toml` to ignored `config.local.toml`. TOML is read with Python tomllib. Unknown options and wrong scalar types are rejected. Do not put secrets in this file. CLI `--config` and `--state` options precede the command.

| Section | Options and behavior |
| --- | --- |
| oci | region, tenancy_id, compartment_id, availability_domain, image_id, subnet_id, ssh_public_key_file. Live operation requires explicit values. The key file contains only a public key. |
| instance | name, shape (A1 Flex only), integer ocpus, memory_gb, boot_volume_gb, boot_volume_vpus_per_gb, assign_public_ip. Defaults: 2/12/50/10 and public IP enabled. |
| safety | dry_run defaults true; allow_live_provisioning, free_tier_acknowledged and allow_paid_resources default false. All live gates must be deliberately satisfied. |
| safety ceilings | max_ocpus=2, max_memory_gb=12, max_total_storage_gb=200. Regional inventory plus requested capacity must fit. Existing non-terminated A1 instances block creation. |
| retry | minimum_seconds=300, maximum_seconds=600. Minimum must be at least 300; maximum cannot be smaller. Re-render systemd units after changes. |
| telegram | enabled=false; notify_on_pause=false optionally sends one pause alert. Credentials are stored separately using interactive setup. |
| logging | level=INFO; allowlisted JSON event messages omit tokens and SDK response bodies. |

`plan` is an offline configuration preview. `validate` is local validation, not verification of IAM, cost or available physical capacity. Live preflight queries OCI separately. IMDSv2 is available as a reusable metadata helper but values are not silently inferred into live configuration.

Storage accounting includes detached volumes and boot volumes across ADs. Instances in STOPPED state are counted; TERMINATED instances are excluded from current resource accounting but recovered terminated requests never trigger replacement. Billing eligibility remains unknown even after this inventory succeeds.
