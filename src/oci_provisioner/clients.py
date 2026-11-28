"""Lazy Instance Principal clients; injected clients bypass authentication."""

from types import SimpleNamespace
from typing import Any

import oci


def create(region: str, signer: Any = None) -> SimpleNamespace:
    signer = signer or oci.auth.signers.InstancePrincipalsSecurityTokenSigner()
    options = dict(signer=signer, timeout=(10, 60), retry_strategy=oci.retry.NoneRetryStrategy())
    return SimpleNamespace(
        compute=oci.core.ComputeClient({"region": region}, **options),
        network=oci.core.VirtualNetworkClient({"region": region}, **options),
        identity=oci.identity.IdentityClient({"region": region}, **options),
        block=oci.core.BlockstorageClient({"region": region}, **options),
    )
