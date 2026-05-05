"""Structured logging setup."""

from __future__ import annotations

import json
import logging as py_logging
import sys
from typing import Any


def setup_logging(level: str = "INFO") -> py_logging.Logger:
    logger = py_logging.getLogger("finance_roundtable_lite")
    if not logger.handlers:
        handler = py_logging.StreamHandler(sys.stderr)
        formatter = py_logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(getattr(py_logging, level.upper(), py_logging.INFO))
    return logger


def log_event(logger: py_logging.Logger, level: str, event: str, **fields: Any) -> None:
    payload = {"event": event, **fields}
    message = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    log_fn = getattr(logger, level.lower(), logger.info)
    log_fn(message)
