# Finance ROUNDTABLE POLICY Lite

Finance ROUNDTABLE POLICY Lite is an offline financial QA benchmark framework. It evaluates whether historical role-level reliability improves aggregation across financial QA and sentiment tasks.

This is not investment advice, not a trading bot, and not an implementation of the original TradingAgents trading graph. TradingAgents is used only as inspiration for a small fixed pool of financial role prompts.

## Scope

The system implements:

- Five role agents: fundamental analyst, news/evidence analyst, sentiment analyst, numeric checker, and risk analyst.
- Standard dataset plan: FinQA, TAT-QA, Financial PhraseBank, FiQA-SA, and FinanceBench open-source sample.
- Four methods: `single_best_role`, `unweighted_aggregator`, `self_confidence_weighted`, and `roundtable_lite`.
- Automatic evaluators, calibration, frozen reliability tables, test evaluation, caching, and report generation.

It does not use live market data, current prices, portfolio execution, bull/bear debate, risk debate, or an LLM grader committee.

## Quick Start

Use Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python experiments/run_prepare_data.py --config configs/experiment_standard.yaml
python experiments/run_calibration.py --config configs/experiment_standard.yaml
python experiments/run_test.py --config configs/experiment_standard.yaml
python experiments/run_report.py --config configs/experiment_standard.yaml
```

On Windows PowerShell:

```powershell
D:\anaconda3\python.exe -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
D:\anaconda3\python.exe experiments/run_prepare_data.py --config configs/experiment_standard.yaml
D:\anaconda3\python.exe experiments/run_calibration.py --config configs/experiment_standard.yaml
D:\anaconda3\python.exe experiments/run_test.py --config configs/experiment_standard.yaml
D:\anaconda3\python.exe experiments/run_report.py --config configs/experiment_standard.yaml
```

## Smoke Test Without API Cost

This path uses tiny built-in fixtures and deterministic mock LLM outputs. It validates the pipeline but does not produce benchmark results.

```bash
python experiments/run_prepare_data.py --config configs/experiment_standard.yaml --dry-run --limit 2
python experiments/run_calibration.py --config configs/experiment_standard.yaml --dry-run --limit 2
python experiments/run_test.py --config configs/experiment_standard.yaml --dry-run --limit 2
python experiments/run_report.py --config configs/experiment_standard.yaml
```

## Configuration

Copy `.env.example` to `.env` and set `DEEPSEEK_API_KEY` for real model runs. Smoke tests use mock mode and do not require an API key.

The default model config is in `configs/experiment_standard.yaml`:

- provider: DeepSeek through an OpenAI-compatible chat completions interface
- model: `deepseek-v4-flash`
- temperature: `0.0`
- role max tokens: `768`
- aggregator max tokens: `1024`

## Dataset Access

`run_prepare_data.py` supports:

- HuggingFace `datasets` loading where public datasets are available.
- Local UnifiedSample JSONL fallback via `--local-data-dir`.
- `--dry-run` fixture samples for no-cost smoke tests.

Standard runs fail clearly if a required dataset is unavailable unless `--allow-missing-datasets` is explicitly set. Missing datasets are not fabricated.

## Artifacts

Artifacts are written under `artifacts/`:

- `artifacts/standard/` for real Standard benchmark outputs.
- `artifacts/smoke/` for archived dry-run fixture outputs.
- `artifacts/objective_v2/` for the completed FinQA/TAT-QA objective v2 rerun.

Important files:

- `artifacts/standard/samples/all_calibration.jsonl`
- `artifacts/standard/samples/all_test.jsonl`
- `artifacts/standard/reliability/reliability_table.csv`
- `artifacts/standard/reliability/reliability_table_pivot.csv`
- `artifacts/standard/predictions/test_predictions_<method>.jsonl`
- `artifacts/standard/reports/test_scores_detailed.jsonl`
- `artifacts/standard/reports/final_report.md`
- `artifacts/standard/reports/final_report_tables.csv`
- `artifacts/standard/reports/cost_summary.csv`

## Tests

```bash
pytest
```

In this workspace the validated interpreter was `D:\anaconda3\python.exe` because the default `python` is Python 3.7.5.

```powershell
D:\anaconda3\python.exe -m pytest
```

## Troubleshooting

- If Python dependency installation fails, check that the interpreter is Python 3.10 or newer.
- If dataset preparation fails, provide local UnifiedSample JSONL files or use `--dry-run` for smoke validation.
- If real LLM runs return empty answers, confirm `DEEPSEEK_API_KEY` is set in `.env` or the environment.
- If a command has already been run, cached LLM responses under `artifacts/standard/cache/` may be reused.

## Status

The real Standard run has completed in this workspace. `artifacts/standard/reports/final_report.md` is the authoritative report for the completed run, and `artifacts/smoke/` contains only archived smoke fixtures.

Objective ROUNDTABLE POLICY Lite v2 has also completed for FinQA and TAT-QA using reused v1 role outputs and no new DeepSeek calls. Its report is `artifacts/objective_v2/reports/objective_v2_report.md`.

See `docs/IMPLEMENTATION_PROGRESS.md` and `docs/RUNBOOK.md` for current implementation status and operations guidance.
