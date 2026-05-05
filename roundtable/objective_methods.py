"""Deterministic objective QA aggregation policies."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Callable, Mapping

from common.types import MethodPrediction, RoleOutput
from evaluation.metrics import evaluate_answer
from roundtable.objective_normalize import (
    CanonicalAnswer,
    canonical_answers_equivalent,
    canonical_to_json,
    canonicalize_objective_answer,
)
from roundtable.reliability import ReliabilityTable


OBJECTIVE_METHODS = [
    "objective_single_best_normalized",
    "objective_weighted_cluster",
    "objective_top2_adjudicator",
    "objective_adaptive_policy",
]


@dataclass(frozen=True)
class ObjectiveReliabilityRow:
    role: str
    effective_score: float
    dataset: str | None = None
    task_category: str | None = None
    subtype: str | None = None
    n_samples: int = 0


class ObjectiveReliability:
    def __init__(
        self,
        rows: list[ObjectiveReliabilityRow] | None = None,
        *,
        fallback_table: ReliabilityTable | None = None,
    ) -> None:
        self.rows = rows or []
        self.fallback_table = fallback_table
        self._by_role_dataset_subtype = {
            (row.role, row.dataset, row.subtype): row
            for row in self.rows
            if row.dataset is not None and row.subtype is not None
        }
        self._by_role_dataset = {
            (row.role, row.dataset): row
            for row in self.rows
            if row.dataset is not None and row.subtype is None
        }
        self._by_role_task = {
            (row.role, row.task_category): row
            for row in self.rows
            if row.task_category is not None and row.dataset is None
        }

    def effective(self, role: str, sample: Mapping[str, Any], subtype: str | None = None) -> float:
        dataset = str(sample.get("dataset", ""))
        task_category = str(sample.get("task_category", ""))
        subtype = subtype or infer_objective_subtype(sample)
        row = self._by_role_dataset_subtype.get((role, dataset, subtype))
        if row is not None:
            return row.effective_score
        row = self._by_role_dataset.get((role, dataset))
        if row is not None:
            return row.effective_score
        row = self._by_role_task.get((role, task_category))
        if row is not None:
            return row.effective_score
        if self.fallback_table is not None:
            return self.fallback_table.effective(role, task_category)
        role_values = [row.effective_score for row in self.rows if row.role == role]
        if role_values:
            return sum(role_values) / len(role_values)
        all_values = [row.effective_score for row in self.rows]
        return sum(all_values) / len(all_values) if all_values else 0.0

    def best_role(self, roles: list[str], sample: Mapping[str, Any], subtype: str | None = None) -> str:
        return max(roles, key=lambda role: (self.effective(role, sample, subtype), -roles.index(role)))

    def ranking(self, roles: list[str], sample: Mapping[str, Any], subtype: str | None = None) -> list[dict[str, Any]]:
        return sorted(
            [{"role": role, "effective_score": self.effective(role, sample, subtype)} for role in roles],
            key=lambda row: row["effective_score"],
            reverse=True,
        )


def infer_objective_subtype(sample: Mapping[str, Any]) -> str:
    metadata = sample.get("metadata", {}) if isinstance(sample.get("metadata"), dict) else {}
    for key in ("answer_type", "derivation_type", "question_type", "answer_subtype"):
        value = metadata.get(key)
        if value:
            return str(value).strip().lower().replace(" ", "_")

    question = str(sample.get("question", "")).lower()
    if any(token in question for token in ("percent", "percentage", "margin", "rate")):
        return "percentage"
    if any(token in question for token in ("increase", "decrease", "change", "difference")):
        return "difference"
    if any(token in question for token in ("how many", "number of", "count")):
        return "count"
    answer_type = str(sample.get("answer_type", "")).lower()
    if answer_type == "number":
        return "numeric"
    if answer_type == "text":
        return "text"
    return "generic"


def _prediction(
    *,
    method: str,
    final_answer: str,
    summary: str,
    used_roles: list[str],
    risk_flags: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> MethodPrediction:
    return {
        "method": method,
        "final_answer": final_answer,
        "aggregation_summary": summary,
        "used_roles": used_roles,
        "risk_flags": risk_flags or [],
        "metadata": metadata or {},
    }


def _role_risk_penalty(output: Mapping[str, Any]) -> float:
    flags = output.get("risk_flags", [])
    if not isinstance(flags, list):
        return 0.5
    return min(3.0, 0.5 * len(flags))


def objective_single_best_normalized(
    sample: Mapping[str, Any],
    role_outputs: Mapping[str, RoleOutput],
    reliability: ObjectiveReliability,
) -> MethodPrediction:
    roles = list(role_outputs)
    subtype = infer_objective_subtype(sample)
    best = reliability.best_role(roles, sample, subtype) if roles else ""
    output = role_outputs.get(best)
    canonical = canonicalize_objective_answer(output.get("final_answer", "") if output else "", sample)
    risk_flags = [] if canonical.parse_success else list(canonical.warnings)
    if not output:
        risk_flags.append("missing_best_role_output")
    return _prediction(
        method="objective_single_best_normalized",
        final_answer=canonical.display_answer if canonical.parse_success else "",
        summary=f"Selected role `{best}` by objective reliability and normalized its answer.",
        used_roles=[best] if best else [],
        risk_flags=risk_flags,
        metadata={
            "selected_role": best,
            "subtype": subtype,
            "canonical": canonical_to_json(canonical),
            "llm_calls_used": 0,
        },
    )


@dataclass
class AnswerCluster:
    canonical: CanonicalAnswer
    roles: list[str]
    role_answers: dict[str, str]
    effective_sum: float = 0.0
    risk_penalty: float = 0.0

    @property
    def consistency_bonus(self) -> float:
        return 2.0 * max(0, len(self.roles) - 1)

    @property
    def cluster_score(self) -> float:
        return self.effective_sum + self.consistency_bonus - self.risk_penalty


def build_answer_clusters(
    sample: Mapping[str, Any],
    role_outputs: Mapping[str, RoleOutput],
    reliability: ObjectiveReliability,
) -> tuple[list[AnswerCluster], list[dict[str, Any]]]:
    subtype = infer_objective_subtype(sample)
    clusters: list[AnswerCluster] = []
    invalid: list[dict[str, Any]] = []
    for role, output in role_outputs.items():
        canonical = canonicalize_objective_answer(output.get("final_answer", ""), sample)
        if not canonical.parse_success:
            invalid.append({"role": role, "answer": output.get("final_answer", ""), "warnings": list(canonical.warnings)})
            continue
        target = None
        for cluster in clusters:
            if canonical_answers_equivalent(cluster.canonical, canonical):
                target = cluster
                break
        if target is None:
            target = AnswerCluster(canonical=canonical, roles=[], role_answers={})
            clusters.append(target)
        target.roles.append(role)
        target.role_answers[role] = str(output.get("final_answer", ""))
        target.effective_sum += max(0.0, reliability.effective(role, sample, subtype))
        target.risk_penalty += _role_risk_penalty(output)
    return clusters, invalid


def _cluster_metadata(cluster: AnswerCluster, invalid: list[dict[str, Any]], subtype: str) -> dict[str, Any]:
    return {
        "subtype": subtype,
        "selected_cluster": {
            "roles": list(cluster.roles),
            "cluster_score": cluster.cluster_score,
            "effective_sum": cluster.effective_sum,
            "consistency_bonus": cluster.consistency_bonus,
            "risk_penalty": cluster.risk_penalty,
            "canonical": canonical_to_json(cluster.canonical),
            "role_answers": dict(cluster.role_answers),
        },
        "invalid_answers": invalid,
        "cluster_count": 1 + 0,  # overwritten by caller when available
        "llm_calls_used": 0,
    }


def objective_weighted_cluster(
    sample: Mapping[str, Any],
    role_outputs: Mapping[str, RoleOutput],
    reliability: ObjectiveReliability,
) -> MethodPrediction:
    subtype = infer_objective_subtype(sample)
    clusters, invalid = build_answer_clusters(sample, role_outputs, reliability)
    if not clusters:
        fallback = objective_single_best_normalized(sample, role_outputs, reliability)
        fallback["method"] = "objective_weighted_cluster"
        fallback["risk_flags"] = [*fallback.get("risk_flags", []), "all_answers_invalid_cluster_fallback"]
        fallback.setdefault("metadata", {})["fallback_method"] = "objective_single_best_normalized"
        fallback["metadata"]["invalid_answers"] = invalid
        return fallback

    role_order = list(role_outputs)
    best = max(
        clusters,
        key=lambda cluster: (
            cluster.cluster_score,
            len(cluster.roles),
            max(reliability.effective(role, sample, subtype) for role in cluster.roles),
            -min(role_order.index(role) for role in cluster.roles),
        ),
    )
    representative_role = max(best.roles, key=lambda role: (reliability.effective(role, sample, subtype), -role_order.index(role)))
    representative = canonicalize_objective_answer(role_outputs[representative_role].get("final_answer", ""), sample)
    metadata = _cluster_metadata(best, invalid, subtype)
    metadata["cluster_count"] = len(clusters)
    metadata["representative_role"] = representative_role
    metadata["agreement"] = len(best.roles)
    return _prediction(
        method="objective_weighted_cluster",
        final_answer=representative.display_answer if representative.parse_success else best.canonical.display_answer,
        summary="Selected the highest-scoring canonical answer cluster using reliability, consistency, and risk penalties.",
        used_roles=list(best.roles),
        risk_flags=[] if not invalid else ["some_role_answers_invalid"],
        metadata=metadata,
    )


def objective_top2_adjudicator(
    sample: Mapping[str, Any],
    role_outputs: Mapping[str, RoleOutput],
    reliability: ObjectiveReliability,
    *,
    enable_llm_adjudicator: bool = False,
    llm_adjudicator: Callable[[Mapping[str, Any], list[tuple[str, str]]], str] | None = None,
) -> MethodPrediction:
    subtype = infer_objective_subtype(sample)
    roles = list(role_outputs)
    ranked = reliability.ranking(roles, sample, subtype)
    top_roles = [row["role"] for row in ranked[:2]]
    if len(top_roles) >= 2:
        first = canonicalize_objective_answer(role_outputs[top_roles[0]].get("final_answer", ""), sample)
        second = canonicalize_objective_answer(role_outputs[top_roles[1]].get("final_answer", ""), sample)
        if canonical_answers_equivalent(first, second):
            return _prediction(
                method="objective_top2_adjudicator",
                final_answer=first.display_answer,
                summary="Top two objective-reliability roles agreed after canonicalization.",
                used_roles=top_roles,
                metadata={
                    "subtype": subtype,
                    "top_roles": top_roles,
                    "canonical": canonical_to_json(first),
                    "llm_calls_used": 0,
                },
            )

    if enable_llm_adjudicator and llm_adjudicator is not None and top_roles:
        candidates = [(role, str(role_outputs[role].get("final_answer", ""))) for role in top_roles]
        selected = llm_adjudicator(sample, candidates)
        allowed = {answer for _, answer in candidates}
        if selected in allowed:
            selected_role = next(role for role, answer in candidates if answer == selected)
            canonical = canonicalize_objective_answer(selected, sample)
            return _prediction(
                method="objective_top2_adjudicator",
                final_answer=canonical.display_answer,
                summary="Constrained adjudicator selected one of the top-2 role answers.",
                used_roles=[selected_role],
                metadata={"subtype": subtype, "top_roles": top_roles, "llm_calls_used": 1},
            )

    fallback = objective_weighted_cluster(sample, role_outputs, reliability)
    fallback["method"] = "objective_top2_adjudicator"
    fallback.setdefault("metadata", {})["top_roles"] = top_roles
    fallback["metadata"]["adjudicator_fallback"] = "objective_weighted_cluster"
    return fallback


def build_objective_reliability_from_scores(
    score_rows: list[Mapping[str, Any]],
    *,
    fallback_table: ReliabilityTable | None = None,
) -> ObjectiveReliability:
    grouped: dict[tuple[str, str | None, str | None, str | None], list[float]] = defaultdict(list)
    for row in score_rows:
        role = str(row["role"])
        dataset = str(row["dataset"])
        task_category = str(row["task_category"])
        subtype = str(row["subtype"])
        score = float(row["score"])
        grouped[(role, dataset, subtype, None)].append(score)
        grouped[(role, dataset, None, None)].append(score)
        grouped[(role, None, None, task_category)].append(score)

    rows = []
    def sort_key(item: tuple[tuple[str, str | None, str | None, str | None], list[float]]) -> tuple[str, str, str, str]:
        role, dataset, subtype, task_category = item[0]
        return role, dataset or "", subtype or "", task_category or ""

    for (role, dataset, subtype, task_category), scores in sorted(grouped.items(), key=sort_key):
        rows.append(
            ObjectiveReliabilityRow(
                role=role,
                dataset=dataset,
                subtype=subtype,
                task_category=task_category,
                effective_score=sum(scores) / len(scores) if scores else 0.0,
                n_samples=len(scores),
            )
        )
    return ObjectiveReliability(rows, fallback_table=fallback_table)


def score_role_outputs_for_reliability(
    samples: list[Mapping[str, Any]],
    role_outputs_by_sample: Mapping[str, Mapping[str, RoleOutput]],
) -> list[dict[str, Any]]:
    rows = []
    for sample in samples:
        sample_id = str(sample["id"])
        subtype = infer_objective_subtype(sample)
        for role, output in role_outputs_by_sample.get(sample_id, {}).items():
            evaluation = evaluate_answer(output.get("final_answer", ""), sample)
            rows.append(
                {
                    "sample_id": sample_id,
                    "dataset": sample["dataset"],
                    "task_category": sample["task_category"],
                    "subtype": subtype,
                    "role": role,
                    "score": evaluation["score"],
                }
            )
    return rows


def select_adaptive_policies(
    policy_dev_samples: list[Mapping[str, Any]],
    role_outputs_by_sample: Mapping[str, Mapping[str, RoleOutput]],
    reliability: ObjectiveReliability,
) -> tuple[dict[tuple[str, str], str], list[dict[str, Any]]]:
    methods = [
        ("objective_single_best_normalized", objective_single_best_normalized),
        ("objective_weighted_cluster", objective_weighted_cluster),
        ("objective_top2_adjudicator", objective_top2_adjudicator),
    ]
    grouped_scores: dict[tuple[str, str, str], list[float]] = defaultdict(list)
    for sample in policy_dev_samples:
        sample_id = str(sample["id"])
        role_outputs = role_outputs_by_sample.get(sample_id, {})
        if not role_outputs:
            continue
        subtype = infer_objective_subtype(sample)
        for method_name, method_func in methods:
            prediction = method_func(sample, role_outputs, reliability)
            evaluation = evaluate_answer(prediction["final_answer"], sample)
            grouped_scores[(str(sample["dataset"]), subtype, method_name)].append(float(evaluation["score"]))
            grouped_scores[(str(sample["dataset"]), "*", method_name)].append(float(evaluation["score"]))

    rows: list[dict[str, Any]] = []
    choices: dict[tuple[str, str], str] = {}
    policy_order = {name: index for index, (name, _) in enumerate(methods)}
    keys = sorted({(dataset, subtype) for dataset, subtype, _ in grouped_scores})
    for dataset, subtype in keys:
        candidates = []
        for method_name, _ in methods:
            scores = grouped_scores.get((dataset, subtype, method_name), [])
            mean_score = sum(scores) / len(scores) if scores else 0.0
            candidates.append((method_name, mean_score, len(scores)))
            rows.append(
                {
                    "dataset": dataset,
                    "subtype": subtype,
                    "method": method_name,
                    "policy_dev_mean_score": mean_score,
                    "n": len(scores),
                    "selected": False,
                }
            )
        selected = max(candidates, key=lambda item: (item[1], -policy_order[item[0]]))[0]
        choices[(dataset, subtype)] = selected
        for row in rows:
            if row["dataset"] == dataset and row["subtype"] == subtype and row["method"] == selected:
                row["selected"] = True
    return choices, rows


def objective_adaptive_policy(
    sample: Mapping[str, Any],
    role_outputs: Mapping[str, RoleOutput],
    reliability: ObjectiveReliability,
    policy_choices: Mapping[tuple[str, str], str],
) -> MethodPrediction:
    subtype = infer_objective_subtype(sample)
    dataset = str(sample.get("dataset", ""))
    selected = policy_choices.get((dataset, subtype)) or policy_choices.get((dataset, "*")) or "objective_weighted_cluster"
    if selected == "objective_single_best_normalized":
        prediction = objective_single_best_normalized(sample, role_outputs, reliability)
    elif selected == "objective_top2_adjudicator":
        prediction = objective_top2_adjudicator(sample, role_outputs, reliability)
    else:
        prediction = objective_weighted_cluster(sample, role_outputs, reliability)
    prediction["method"] = "objective_adaptive_policy"
    prediction.setdefault("metadata", {})["selected_policy"] = selected
    prediction["metadata"]["subtype"] = subtype
    return prediction
