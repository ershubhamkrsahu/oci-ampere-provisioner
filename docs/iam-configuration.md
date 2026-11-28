# IAM configuration

Authentication establishes the host's identity; authorization determines which operations it may perform. Instance Principals use OCI-managed instance certificates, avoiding private API signing keys on the host. Restrict who can execute code on the host because they may inherit its permissions.

Create a dynamic group, for example `oci-provisioner-group`, matching only the provisioner:

```text
ALL {instance.id = 'YOUR_PROVISIONER_INSTANCE_OCID'}
```

For a dedicated target compartment `TargetCompartment`, start from these scoped policies and adapt network/image scope if resources reside elsewhere:

```text
Allow dynamic-group oci-provisioner-group to read instance-family in compartment TargetCompartment
Allow dynamic-group oci-provisioner-group to read virtual-network-family in compartment TargetCompartment
Allow dynamic-group oci-provisioner-group to {INSTANCE_CREATE, INSTANCE_IMAGE_READ, VNIC_CREATE, VNIC_ATTACH, SUBNET_ATTACH} in compartment TargetCompartment
```

Inventory additionally needs visibility of instances and volumes in every compartment, including root. Grant the equivalent read policies separately in every compartment, or use tenancy-scoped read permissions when your security policy permits:

```text
Allow dynamic-group oci-provisioner-group to read instances in tenancy
Allow dynamic-group oci-provisioner-group to read volume-family in tenancy
```

This wider read visibility is required by conservative regional accounting; it does not grant creation across the tenancy. Instance Principals receive compartment inspection inherently. Inventory failures block provisioning rather than treating inaccessible compartments as empty.

The original root-compartment deployment used broader tenancy-scoped reads of instance-family, instances, virtual-network-family and volume-family, plus `{INSTANCE_CREATE, VNIC_CREATE, VNIC_ATTACH, SUBNET_ATTACH}` in tenancy. That is simpler but not the recommended production scope. `read instance-family` includes image read; `inspect instances` is redundant alongside read and insufficient by itself for ListInstances. Where image reads are not otherwise granted, include `INSTANCE_IMAGE_READ` explicitly.

The official LaunchInstance permission table lists INSTANCE_CREATE, INSTANCE_IMAGE_READ, VNIC_CREATE, VNIC_ATTACH and SUBNET_ATTACH. Optional NSG membership needs NETWORK_SECURITY_GROUP_UPDATE_MEMBERS and VNIC_ASSOCIATE_NETWORK_SECURITY_GROUP; compute clusters, custom encryption keys, marketplace images and defined-tag defaults can require additional permissions. This application does not configure those optional features. Do not broaden to unrestricted manage-all permissions to work around errors.

Allow policy and dynamic-group changes time to propagate. For NotAuthorizedOrNotFound, check membership, compartment, region, actual resource existence and all dependent-resource scopes. Test read-only discovery first. Consult OCI Audit using a separately authorized operator when investigating failures. Do not expose OCIDs in public bug reports.

Verified against [OCI core permission tables](https://docs.oracle.com/en-us/iaas/Content/Identity/Reference/corepolicyreference.htm) and [Instance Principals](https://docs.oracle.com/en-us/iaas/Content/Identity/Tasks/callingservicesfrominstances.htm), 2026-11-28. These policies have not been applied to a live tenancy by this reconstruction.
