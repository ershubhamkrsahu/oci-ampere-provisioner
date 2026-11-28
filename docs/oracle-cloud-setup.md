# OCI setup and billing boundaries

Use an existing lightweight Ubuntu AMD Micro host in your intended region. This project does not create its own host, VCN, subnet, security lists, internet gateway or IAM policies. Configure those explicitly in the Console. The historical reference environment was ap-mumbai-1, Ubuntu Minimal AMD64, approximately 952 MiB usable RAM, 50 GB boot storage and 2 GB swap.

For the target, select VM.Standard.A1.Flex, Ubuntu 24.04 Minimal ARM64, an appropriate subnet and availability domain. Default target resources are 2 OCPUs, 12 GB RAM, 50 GB boot storage and 10 VPUs/GB. Public-IP assignment requires an eligible subnet; access also requires suitable routes, gateway and security rules. Restrict SSH ingress to trusted source addresses. Fault domain is omitted for automatic selection.

Run read-only discovery, inspect compatible images newest first, then copy the exact image ID into private configuration. The application never treats a shape listing as proof of physical capacity and never auto-selects a launch image.

## Current published allowance

Reviewed 2026-11-28: Oracle's [Always Free resource documentation](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm) lists 1,500 A1 OCPU-hours and 9,000 GB-hours per month, equivalent to 2 OCPUs and 12 GB for Always Free tenancies; it lists 200 GB combined boot/block storage and up to two AMD Micro instances. Check the current page and your tenancy before acting; older references to larger A1 allowances may no longer apply. Compute eligibility is tied to the home region. Idle eligible instances may be reclaimed.

These are published allowances, not a promise about your bill. Existing resources, historical monthly use, tenancy type, performance settings, backups and other services matter. This program inventories current compute and volumes across all compartments in one region; it cannot certify historical consumption, entitlements or every billable service. Consequently `allow_paid_resources=false` blocks live launch. Explicitly opting into possible charges still enforces local configured resource ceilings and duplicate checks.

Resource snapshots can race with other actors. Use OCI quotas and budgets as additional controls; budgets are alerts, not a guaranteed spending cap. Do not run parallel capacity hunters or rotate accounts/regions to evade limits.
