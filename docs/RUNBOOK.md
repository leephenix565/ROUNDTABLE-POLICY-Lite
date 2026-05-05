# Runbook

## Overview

Finance ROUNDTABLE POLICY Lite is an offline financial QA benchmark framework. It does not provide investment advice, execute trades, use live market data, or run the original TradingAgents trading graph.

## Environment Setup

Use Python 3.10 or newer. The default `python` on this machine is Python 3.7.5, which is too old for the specified dependencies. In the current environment, `D:\anaconda3\python.exe` is Python 3.12.7 and was used for validation.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On Windows PowerShell, choose a Python 3.10+ interpreter explicitly if needed:

```powershell
D:\anaconda3\python.exe -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## API Key Configuration

Set `DEEPSEEK_API_KEY` in `.env` or the process environment. Do not store API keys in documentation, source files, or logs.

```powershell
Copy-Item .env.example .env
notepad .env
```

`DEEPSEEK_BASE_URL` is optional and defaults to `https://api.deepseek.com`.

## Dataset Preparation

Standard run:

```powershell
D:\anaconda3\python.exe experiments/run_prepare_data.py --config configs/experiment_standard.yaml
```

Dry-run fixture path:

```powershell
D:\anaconda3\python.exe experiments/run_prepare_data.py --config configs/experiment_standard.yaml --dry-run --limit 2
```

Local fallback:

```powershell
D:\anaconda3\python.exe experiments/run_prepare_data.py --config configs/experiment_standard.yaml --local-data-dir /path/to/local_data
```

Expected local subdirectories are named `finqa`, `tatqa`, `fpb`, `fiqa`, and `financebench`. Each may contain `calibration.jsonl` and/or `test.jsonl` in UnifiedSample format.

## Calibration

```powershell
D:\anaconda3\python.exe experiments/run_calibration.py --config configs/experiment_standard.yaml
```

No-cost smoke calibration:

```powershell
D:\anaconda3\python.exe experiments/run_calibration.py --config configs/experiment_standard.yaml --dry-run --limit 2
```

Outputs:

- `artifacts/standard/role_outputs/calibration_role_outputs.jsonl`
- `artifacts/standard/reliability/calibration_scores.jsonl`
- `artifacts/standard/reliability/reliability_table.csv`
- `artifacts/standard/reliability/reliability_table_pivot.csv`
- `artifacts/standard/reliability/reliability_summary.json`

## Test Evaluation

```powershell
D:\anaconda3\python.exe experiments/run_test.py --config configs/experiment_standard.yaml
```

No-cost smoke test:

```powershell
D:\anaconda3\python.exe experiments/run_test.py --config configs/experiment_standard.yaml --dry-run --limit 2
```

Outputs:

- `artifacts/standard/role_outputs/test_role_outputs.jsonl`
- `artifacts/standard/predictions/test_predictions_single_best_role.jsonl`
- `artifacts/standard/predictions/test_predictions_unweighted_aggregator.jsonl`
- `artifacts/standard/predictions/test_predictions_self_confidence_weighted.jsonl`
- `artifacts/standard/predictions/test_predictions_roundtable_lite.jsonl`
- `artifacts/standard/reports/test_scores_detailed.jsonl`
- `artifacts/standard/reports/test_scores_by_method_dataset.csv`
- `artifacts/standard/reports/test_scores_by_method_category.csv`

## Report Generation

```powershell
D:\anaconda3\python.exe experiments/run_report.py --config configs/experiment_standard.yaml
```

Outputs:

- `artifacts/standard/reports/final_report.md`
- `artifacts/standard/reports/final_report_tables.csv`
- `artifacts/standard/reports/cost_summary.csv`

## Objective v2 FinQA/TAT-QA Run

Objective ROUNDTABLE POLICY Lite v2 reuses the completed Standard v1 role outputs and evaluates deterministic objective policies only on FinQA and TAT-QA. It writes to `artifacts/objective_v2/` and does not overwrite `artifacts/standard/`.

Small smoke run:

```powershell
D:\anaconda3\python.exe experiments/run_objective_v2.py --config configs/experiment_standard.yaml --limit 20
```

Full objective v2 run:

```powershell
D:\anaconda3\python.exe experiments/run_objective_v2.py --config configs/experiment_standard.yaml
```

Default behavior uses no new DeepSeek calls. `--enable-llm-adjudicator` is available for constrained candidate-only adjudication experiments, but it is off by default and was not used for the completed v2 run.

Objective v2 outputs:

- `artifacts/objective_v2/predictions/test_predictions_objective_single_best_normalized.jsonl`
- `artifacts/objective_v2/predictions/test_predictions_objective_weighted_cluster.jsonl`
- `artifacts/objective_v2/predictions/test_predictions_objective_top2_adjudicator.jsonl`
- `artifacts/objective_v2/predictions/test_predictions_objective_adaptive_policy.jsonl`
- `artifacts/objective_v2/reports/objective_v2_scores_detailed.jsonl`
- `artifacts/objective_v2/reports/objective_v2_scores_by_method_dataset.csv`
- `artifacts/objective_v2/reports/objective_v2_policy_choices.csv`
- `artifacts/objective_v2/reports/objective_v2_comparison_vs_v1.csv`
- `artifacts/objective_v2/reports/objective_v2_cluster_stats.csv`
- `artifacts/objective_v2/reports/objective_v2_report.md`

## Smoke Test

```powershell
D:\anaconda3\python.exe experiments/run_prepare_data.py --config configs/experiment_standard.yaml --dry-run --limit 2
D:\anaconda3\python.exe experiments/run_calibration.py --config configs/experiment_standard.yaml --dry-run --limit 2
D:\anaconda3\python.exe experiments/run_test.py --config configs/experiment_standard.yaml --dry-run --limit 2
D:\anaconda3\python.exe experiments/run_report.py --config configs/experiment_standard.yaml
```

This validates the code path without external datasets or API calls. The resulting artifacts are fixtures, not benchmark results.

## Resume After Interruption

Read `docs/IMPLEMENTATION_PROGRESS.md`, then continue from the current phase and task board state.

Real Standard calibration and test scripts support resumable batching. Use these when a long run is interrupted or when API throughput needs to be controlled:

```powershell
D:\anaconda3\python.exe experiments/run_calibration.py --config configs/experiment_standard.yaml --max-new-outputs 1000
D:\anaconda3\python.exe experiments/run_test.py --config configs/experiment_standard.yaml --max-new-samples 250
```

The scripts reuse existing JSONL outputs and cache entries, append only missing work, and rebuild summary artifacts from accumulated rows.

## Expected Artifact Paths

- Smoke archive: `artifacts/smoke/`
- Real Standard outputs: `artifacts/standard/`
- Objective v2 outputs: `artifacts/objective_v2/`
- Standard samples: `artifacts/standard/samples/`
- Standard cache: `artifacts/standard/cache/`
- Standard role outputs: `artifacts/standard/role_outputs/`
- Standard reliability: `artifacts/standard/reliability/`
- Standard predictions: `artifacts/standard/predictions/`
- Standard reports: `artifacts/standard/reports/`

## Real Standard Execution Status

Scaffold, unit tests, CLI checks, and the dry-run smoke pipeline are complete. The smoke outputs were archived under `artifacts/smoke/` and are not benchmark results.

The real Standard benchmark is complete as of the current session. It used 3,063 calibration samples and 2,300 test samples, wrote artifacts under `artifacts/standard/`, and generated `artifacts/standard/reports/final_report.md` with run status `full_standard`.

The local process and repository-root `.env` did not expose `DEEPSEEK_API_KEY` during validation, so the user-supplied key was injected only into subprocess environments for this session. The key was not written to repo files, docs, logs, artifacts, or cache. Future sessions should set `DEEPSEEK_API_KEY` in the process environment or a local `.env` file before running real API commands.

## Objective v2 Execution Status

Objective v2 is complete for FinQA and TAT-QA. It reused v1 role outputs from `artifacts/standard/`, used no new DeepSeek calls, and generated the final report at `artifacts/objective_v2/reports/objective_v2_report.md`.

## TradingAgents Status

Official TradingAgents is not downloaded as a clone/submodule, is not in `requirements.txt`, is not configured in this project, and is not importable in the validated Python environment. This is not a blocker for Finance ROUNDTABLE POLICY Lite. The Lite experiment uses the self-contained TradingAgents-style five-role prompt pool and does not run any official TradingAgents trading graph, debate graph, risk debate, or portfolio execution.

## Troubleshooting

- Use Python 3.10 or newer. The default `python` in this workspace is Python 3.7.5 and is too old.
- If dataset loading fails, use `--dry-run` for smoke checks or provide local UnifiedSample JSONL files.
- If `DEEPSEEK_API_KEY` is missing, real LLM runs return structured fallback outputs with risk flags; dry-run mode does not need a key.
- LLM calls for Standard are cached under `artifacts/standard/cache/`. Re-running the same request should reuse cache.
- Known environment note: `rg.exe` was not executable in the current shell session, so PowerShell file search commands were used as a fallback.
