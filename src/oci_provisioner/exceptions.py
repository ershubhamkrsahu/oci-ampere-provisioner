"""Safe error classification without echoing SDK response bodies."""

from enum import Enum

import oci


class Failure(str, Enum):
    CAPACITY = "capacity"
    AUTHORIZATION = "authorization"
    CONFIGURATION = "configuration"
    LIMIT = "service_limit"
    QUOTA = "quota"
    THROTTLED = "throttled"
    AMBIGUOUS = "ambiguous"


def classify(error: Exception) -> Failure:
    if not isinstance(error, oci.exceptions.ServiceError):
        return Failure.AMBIGUOUS
    if (
        error.status == 500
        and error.code == "InternalError"
        and "out of host capacity" in (error.message or "").lower()
    ):
        return Failure.CAPACITY
    if error.status in (401, 403, 404):
        return Failure.AUTHORIZATION
    if error.status == 429:
        return Failure.THROTTLED
    if error.code in ("LimitExceeded", "ServiceLimitExceeded"):
        return Failure.LIMIT
    if error.code == "QuotaExceeded":
        return Failure.QUOTA
    if error.status == 400:
        return Failure.CONFIGURATION
    return Failure.AMBIGUOUS
