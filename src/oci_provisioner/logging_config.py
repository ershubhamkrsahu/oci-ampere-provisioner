"""Allowlisted JSON events; never serialize arbitrary SDK responses or credentials."""

import json
import logging


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps({"level": record.levelname, "event": record.getMessage()})


def configure(level: str) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("oci_provisioner")
    logger.handlers = [handler]
    logger.setLevel(level)
    logger.propagate = False
