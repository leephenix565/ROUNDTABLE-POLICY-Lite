"""Reliability table data structures and calculations."""

from __future__ import annotations

import math
import csv
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping

import numpy as np

from common.io import ensure_dir, write_csv, write_json


OPEN_BOOK_CATEGORY = "open_book_filing_qa"
PROXY_SOURCE_CATEGORIES = ["financial_numeric_qa", "table_text_qa"]


@dataclass(frozen=True)
class ReliabilityRow:
    role: str
    task_category: str
    mean_score: float
    uncertainty: float
    effective_score: float
    n_samples: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def clamp_score(value: float) -> float:
    return max(0.0, min(100.0, float(value)))


def mean_score(scores: Iterable[float]) -> float:
    values = [float(score) for score in scores]
    if not values:
        return 0.0
    return float(np.mean(values))


def bootstrap_uncertainty(scores: list[float], *, bootstrap_samples: int = 1000, seed: int = 42) -> float:
    if not scores:
        return 0.0
    values = np.array(scores, dtype=float)
    if len(values) < 20:
        if len(values) <= 1:
            return 10.0
        standard_error = float(np.std(values, ddof=1) / math.sqrt(len(values)))
        return max(10.0, standard_error * 1.96)

    rng = np.random.default_rng(seed)
    boot_means = []
    for _ in range(bootstrap_samples):
        sample = rng.choice(values, size=len(values), replace=True)
        boot_means.append(float(np.mean(sample)))
    lower, upper = np.percentile(boot_means, [2.5, 97.5])
    return float((upper - lower) / 2.0)


def effective_score(mean: float, uncertainty: float, lambda_uncertainty: float = 1.0) -> float:
    return clamp_score(float(mean) - float(lambda_uncertainty) * float(uncertainty))


def build_reliability_rows(
    score_rows: Iterable[Mapping[str, Any]],
    *,
    bootstrap_samples: int = 1000,
    lambda_uncertainty: float = 1.0,
    seed: int = 42,
) -> list[ReliabilityRow]:
    grouped: dict[tuple[str, str], list[float]] = defaultdict(list)
    for row in score_rows:
        role = str(row["role"])
        category = str(row["task_category"])
        grouped[(role, category)].append(float(row["score"]))

    output: list[ReliabilityRow] = []
    for (role, category), scores in sorted(grouped.items()):
        mean = mean_score(scores)
        uncertainty = bootstrap_uncertainty(scores, bootstrap_samples=bootstrap_samples, seed=seed)
        output.append(
            ReliabilityRow(
                role=role,
                task_category=category,
                mean_score=mean,
                uncertainty=uncertainty,
                effective_score=effective_score(mean, uncertainty, lambda_uncertainty),
                n_samples=len(scores),
            )
        )
    return output


def add_financebench_proxy_rows(rows: Iterable[ReliabilityRow]) -> list[ReliabilityRow]:
    output = list(rows)
    table = ReliabilityTable(output)
    existing = {(row.role, row.task_category) for row in output}
    for role in table.roles():
        if (role, OPEN_BOOK_CATEGORY) in existing:
            continue
        proxy = table.financebench_proxy(role)
        output.append(
            ReliabilityRow(
                role=role,
                task_category=OPEN_BOOK_CATEGORY,
                mean_score=proxy,
                uncertainty=0.0,
                effective_score=proxy,
                n_samples=0,
            )
        )
    return sorted(output, key=lambda row: (row.task_category, row.role))


def save_reliability_artifacts(rows: Iterable[ReliabilityRow], output_dir: str | Path) -> dict[str, str]:
    resolved_dir = ensure_dir(output_dir)
    row_list = list(rows)
    fieldnames = ["role", "task_category", "mean_score", "uncertainty", "effective_score", "n_samples"]
    table_path = write_csv(resolved_dir / "reliability_table.csv", [row.to_dict() for row in row_list], fieldnames)

    categories = sorted({row.task_category for row in row_list})
    pivot_rows = []
    by_role: dict[str, dict[str, ReliabilityRow]] = defaultdict(dict)
    for row in row_list:
        by_role[row.role][row.task_category] = row
    for role in sorted(by_role):
        pivot_row: dict[str, Any] = {"role": role}
        for category in categories:
            row = by_role[role].get(category)
            pivot_row[category] = "" if row is None else row.effective_score
        pivot_rows.append(pivot_row)
    pivot_path = write_csv(resolved_dir / "reliability_table_pivot.csv", pivot_rows, ["role", *categories])

    table = ReliabilityTable(row_list)
    summary = {
        "n_rows": len(row_list),
        "roles": table.roles(),
        "categories": table.categories(),
        "best_role_by_category": {
            category: table.best_role(
                [row.role for row in row_list if row.task_category == category],
                category,
            )
            for category in categories
            if [row.role for row in row_list if row.task_category == category]
        },
        "financebench_proxy_category": OPEN_BOOK_CATEGORY,
        "proxy_source_categories": PROXY_SOURCE_CATEGORIES,
    }
    summary_path = write_json(resolved_dir / "reliability_summary.json", summary)
    return {
        "reliability_table": str(table_path),
        "reliability_table_pivot": str(pivot_path),
        "reliability_summary": str(summary_path),
    }


def load_reliability_table(path: str | Path) -> ReliabilityTable:
    rows: list[dict[str, Any]] = []
    with Path(path).open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            rows.append(
                {
                    "role": row["role"],
                    "task_category": row["task_category"],
                    "mean_score": float(row["mean_score"]),
                    "uncertainty": float(row["uncertainty"]),
                    "effective_score": float(row["effective_score"]),
                    "n_samples": int(float(row["n_samples"])),
                }
            )
    return ReliabilityTable(rows)


class ReliabilityTable:
    def __init__(self, rows: Iterable[ReliabilityRow | Mapping[str, Any]]):
        self.rows: list[ReliabilityRow] = [
            row
            if isinstance(row, ReliabilityRow)
            else ReliabilityRow(
                role=str(row["role"]),
                task_category=str(row["task_category"]),
                mean_score=float(row["mean_score"]),
                uncertainty=float(row["uncertainty"]),
                effective_score=float(row["effective_score"]),
                n_samples=int(row["n_samples"]),
            )
            for row in rows
        ]
        self._by_role_category = {(row.role, row.task_category): row for row in self.rows}

    def roles(self) -> list[str]:
        return sorted({row.role for row in self.rows})

    def categories(self) -> list[str]:
        return sorted({row.task_category for row in self.rows})

    def get(self, role: str, task_category: str) -> ReliabilityRow | None:
        return self._by_role_category.get((role, task_category))

    def effective(self, role: str, task_category: str) -> float:
        row = self.get(role, task_category)
        if row is not None:
            return row.effective_score
        if task_category == OPEN_BOOK_CATEGORY:
            return self.financebench_proxy(role)
        return self.global_role_mean(role)

    def global_role_mean(self, role: str) -> float:
        values = [row.effective_score for row in self.rows if row.role == role]
        if values:
            return float(np.mean(values))
        all_values = [row.effective_score for row in self.rows]
        return float(np.mean(all_values)) if all_values else 0.0

    def financebench_proxy(self, role: str) -> float:
        values = []
        for category in PROXY_SOURCE_CATEGORIES:
            row = self.get(role, category)
            if row is not None:
                values.append(row.effective_score)
        if values:
            return float(np.mean(values))
        return self.global_role_mean(role)

    def best_role(self, roles: list[str], task_category: str) -> str:
        return max(roles, key=lambda role: (self.effective(role, task_category), -roles.index(role)))

    def ranking(self, roles: list[str], task_category: str) -> list[dict[str, Any]]:
        ranked = [
            {"role": role, "effective_score": self.effective(role, task_category)}
            for role in roles
        ]
        return sorted(ranked, key=lambda row: row["effective_score"], reverse=True)

    def to_dicts(self) -> list[dict[str, Any]]:
        return [row.to_dict() for row in self.rows]
