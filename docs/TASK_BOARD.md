# Task Board

## Backlog
- [ ] Optional: improve evaluator coverage beyond the Lite deterministic scorers.
- [ ] Optional: add local dataset schema examples for users who cannot access HuggingFace.
- [ ] Optional: tune prompts or role selection and rerun as a new versioned experiment.
- [ ] Optional: investigate why adaptive policy under-selected normalized single-best on TAT-QA despite full-test normalized single-best being strongest.

## In Progress
- [ ] None.

## Done
- [x] Confirmed `finance_roundtable_lite_codex_spec.md` exists and is canonical.
- [x] Implemented the scaffold, utilities, dataset adapters, role prompts, role runner, LLM client, calibration, aggregation methods, test pipeline, reporting, README, runbook, and tests.
- [x] Archived prior dry-run smoke artifacts under `artifacts/smoke/`.
- [x] Reconfigured Standard output paths to `artifacts/standard/`.
- [x] Checked official TradingAgents installation status.
- [x] Verified DeepSeek API access with `deepseek-v4-flash`, JSON mode, and thinking disabled.
- [x] Prepared real Standard datasets: 3,063 calibration samples and 2,300 test samples.
- [x] Completed real Standard calibration with 10,189 calibration role outputs.
- [x] Completed real Standard test evaluation with 2,300 test samples and 9,200 method predictions.
- [x] Generated `artifacts/standard/reports/final_report.md`, `final_report_tables.csv`, and `cost_summary.csv`.
- [x] Ran the full unit test suite after the real run: 49 tests passed.
- [x] Replaced leaked `.env.example` API key value with a placeholder and verified a repository-wide supplied-secret scan found 0 matches.
- [x] Implemented Objective ROUNDTABLE POLICY Lite v2 for FinQA/TAT-QA only.
- [x] Reused v1 role outputs from `artifacts/standard/` and avoided new DeepSeek calls by default.
- [x] Added objective answer canonicalization, weighted clustering, constrained top-2 adjudication fallback, and adaptive policy selection from calibration policy-dev.
- [x] Generated objective v2 artifacts under `artifacts/objective_v2/`.
- [x] Ran final full pytest after v2: 62 tests passed.

## Deferred / Out of Scope
- [ ] Original TradingAgents trading graph, bull/bear debate, risk debate, portfolio execution, or live trading flow.
- [ ] Live market data, current price APIs, SEC live retrieval, paid finance data APIs, and browsing during benchmark inference.
- [ ] LLM grader committee, fine-tuning, reinforcement learning, and test-time reliability updates.
