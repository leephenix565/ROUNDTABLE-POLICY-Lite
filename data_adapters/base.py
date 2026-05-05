"""Base dataset adapter utilities."""

from __future__ import annotations

import random
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

from common.types import UnifiedSample, validate_unified_sample


class DatasetLoadError(RuntimeError):
    """Raised when a required dataset cannot be loaded."""


@dataclass(frozen=True)
class DatasetSplit:
    calibration: list[UnifiedSample]
    test: list[UnifiedSample]


class DatasetAdapter:
    dataset_name: str

    def load(self, *, dry_run: bool = False, limit: int | None = None) -> DatasetSplit:
        raise NotImplementedError


def validate_samples(samples: Iterable[Mapping[str, Any]]) -> list[UnifiedSample]:
    return [validate_unified_sample(sample) for sample in samples]


def deterministic_sample(items: Sequence[Any], n: int, seed: int) -> list[Any]:
    if n <= 0:
        return []
    if len(items) <= n:
        return list(items)
    rng = random.Random(seed)
    indices = list(range(len(items)))
    rng.shuffle(indices)
    selected = sorted(indices[:n])
    return [items[index] for index in selected]


def stratified_sample(
    items: Sequence[Mapping[str, Any]],
    n: int,
    seed: int,
    label_key: str = "gold_answer",
) -> list[Mapping[str, Any]]:
    if n <= 0:
        return []
    if len(items) <= n:
        return list(items)

    by_label: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for item in items:
        by_label[str(item.get(label_key, ""))].append(item)

    rng = random.Random(seed)
    labels = sorted(by_label)
    allocations: dict[str, int] = {}
    remaining = n
    for index, label in enumerate(labels):
        available = len(by_label[label])
        if index == len(labels) - 1:
            take = min(available, remaining)
        else:
            ideal = round(n * available / len(items))
            take = min(available, max(1, ideal))
        allocations[label] = take
        remaining -= take

    while remaining > 0:
        progressed = False
        for label in labels:
            if remaining <= 0:
                break
            if allocations[label] < len(by_label[label]):
                allocations[label] += 1
                remaining -= 1
                progressed = True
        if not progressed:
            break

    selected: list[Mapping[str, Any]] = []
    for label in labels:
        bucket = list(by_label[label])
        rng.shuffle(bucket)
        selected.extend(bucket[: allocations[label]])
    return sorted(selected, key=lambda row: str(row.get("id", "")))


def truncate_for_dry_run(samples: Sequence[UnifiedSample], limit: int | None) -> list[UnifiedSample]:
    if limit is None:
        return list(samples)
    return list(samples)[: max(0, limit)]
