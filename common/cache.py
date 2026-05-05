"""Cache key and on-disk cache helpers."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Mapping

from common.io import ensure_parent_dir, read_json, write_json


def stable_json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def make_cache_key(payload: Mapping[str, Any]) -> str:
    encoded = stable_json_dumps(payload).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def cache_file(cache_dir: str | Path, cache_key: str) -> Path:
    return Path(cache_dir) / f"{cache_key}.json"


def read_cache(cache_dir: str | Path, cache_key: str) -> dict[str, Any] | None:
    path = cache_file(cache_dir, cache_key)
    if not path.exists():
        return None
    return read_json(path)


def write_cache(cache_dir: str | Path, cache_key: str, payload: Mapping[str, Any]) -> Path:
    path = ensure_parent_dir(cache_file(cache_dir, cache_key))
    return write_json(path, payload)


def approx_tokens(text: str) -> int:
    return int(math.ceil(len(text) / 4))
