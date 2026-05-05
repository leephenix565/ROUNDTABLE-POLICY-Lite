# Finance ROUNDTABLE POLICY Lite Agent Instructions

## Project Overview

This repository implements Finance ROUNDTABLE POLICY Lite, an offline financial QA benchmark framework. It uses five financial role agents as independent proposers, learns a frozen role-by-task reliability table from calibration data, and evaluates four aggregation methods on held-out benchmark splits.

This project is not a trading system and must not run the original TradingAgents trading graph, bull/bear debate, risk debate, live market data tools, portfolio execution, or real trading flow.

## Non-Negotiable Constraints

- Treat `finance_roundtable_lite_codex_spec.md` as the canonical implementation plan.
- Use only these role agents: `fundamental_analyst`, `news_evidence_analyst`, `sentiment_analyst`, `numeric_checker`, `risk_analyst`.
- Implement only these methods: `single_best_role`, `unweighted_aggregator`, `self_confidence_weighted`, `roundtable_lite`.
- Do not use live finance data, current market prices, browsing, paid market data APIs, or external facts during benchmark inference.
- Do not use an LLM grader committee.
- Do not update reliability tables from test data.
- Do not fabricate benchmark results when datasets or API keys are unavailable.
- Keep role and aggregator outputs strict JSON.
- Update progress docs at every phase: `docs/IMPLEMENTATION_PROGRESS.md`, `docs/TASK_BOARD.md`, `docs/DECISIONS.md`, `docs/BLOCKERS.md`, `docs/VALIDATION_LOG.md`, and `docs/RUNBOOK.md`.

## Setup Commands

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `DEEPSEEK_API_KEY` in `.env` or the environment before real LLM runs.

## Test Commands

```bash
pytest
python experiments/run_prepare_data.py --config configs/experiment_standard.yaml --dry-run --limit 2
python experiments/run_calibration.py --config configs/experiment_standard.yaml --dry-run --limit 2
python experiments/run_test.py --config configs/experiment_standard.yaml --dry-run --limit 2
python experiments/run_report.py --config configs/experiment_standard.yaml
```

## Code Style Expectations

- Use Python type hints.
- Keep modules small and testable.
- Prefer dataclasses or typed schemas for structured records.
- Use deterministic seeds from config.
- Surface errors clearly and persist unresolved blockers in `docs/BLOCKERS.md`.
- Use local cache for all LLM calls.
- Avoid broad exception handling unless the error is logged and returned as structured failure details.
- Keep comments concise and useful.

## Data and Evaluation Rules

- Calibration data may build reliability tables.
- Test data must never update reliability tables.
- Unit tests and smoke tests must not require a paid API call.
- Classification aggregation must be code-only, not LLM-based.
- FinanceBench results are auxiliary and should be described cautiously.
