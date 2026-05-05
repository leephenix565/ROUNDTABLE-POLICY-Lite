# Codex Master Prompt — Finance ROUNDTABLE POLICY Lite

Copy everything below into Codex. Put `finance_roundtable_lite_codex_spec.md` in the repository root before starting, or paste its content into the repo as that file.

---

You are Codex acting as an autonomous senior software engineer. Your task is to implement the complete **Finance ROUNDTABLE POLICY Lite** project from the specification document `finance_roundtable_lite_codex_spec.md`.

## 0. Non-negotiable operating rules

1. Treat `finance_roundtable_lite_codex_spec.md` as the canonical implementation plan.
2. Do **not** run the original TradingAgents trading graph, bull/bear debate, risk debate, live market data, portfolio execution, or real trading flow.
3. Implement only the simplified offline financial QA benchmark system described in the spec.
4. Use 5 financial role agents only:
   - `fundamental_analyst`
   - `news_evidence_analyst`
   - `sentiment_analyst`
   - `numeric_checker`
   - `risk_analyst`
5. Use the Standard dataset plan:
   - FinQA: 500 calibration + 500 test
   - TAT-QA: 500 calibration + 500 test
   - Financial PhraseBank: 1,000 calibration + 1,000 test
   - FiQA-SA: train + validation as calibration, test as test
   - FinanceBench open-source sample: 150 held-out test only
6. Implement exactly these methods:
   - `single_best_role`
   - `unweighted_aggregator`
   - `self_confidence_weighted`
   - `roundtable_lite`
7. Do not use an LLM grader committee.
8. Do not update the reliability table from test data.
9. Do not browse or use external finance/current market data during benchmark inference.
10. Do not ask for clarification unless truly blocked. Make reasonable assumptions, document them in `docs/DECISIONS.md`, and continue.
11. Favor a working, tested implementation over partial planning.
12. Do not silently swallow errors. Surface them clearly, log them, and record persistent blockers in `docs/BLOCKERS.md`.

## 1. Required persistent progress documentation

Before implementing code, create and maintain these files:

```text
docs/IMPLEMENTATION_PROGRESS.md
docs/TASK_BOARD.md
docs/DECISIONS.md
docs/BLOCKERS.md
docs/VALIDATION_LOG.md
docs/RUNBOOK.md
```

These docs are part of the deliverable. They must be updated throughout the implementation.

### 1.1 `docs/IMPLEMENTATION_PROGRESS.md`

Maintain a chronological project log. Update it:

- before starting each phase;
- after finishing each phase;
- after any major design decision;
- after any failed test or blocker;
- before ending the session.

Use this structure:

```markdown
# Implementation Progress

## Current Status
- Current phase: <phase number and name>
- Current state: not_started | in_progress | blocked | completed
- Last updated: <timestamp if easy, otherwise current session marker>
- Overall completion estimate: <0-100%>

## Phase Checklist
- [ ] Phase 0 — Preflight and planning docs
- [ ] Phase 1 — Repository scaffold and agent instructions
- [ ] Phase 2 — Core schemas, config, IO, logging, cache
- [ ] Phase 3 — Evaluation utilities and unit tests
- [ ] Phase 4 — Dataset adapters and sample preparation
- [ ] Phase 5 — DeepSeek/OpenAI-compatible LLM client
- [ ] Phase 6 — Role prompts and role runner
- [ ] Phase 7 — Calibration and reliability table
- [ ] Phase 8 — Aggregation methods
- [ ] Phase 9 — Experiment scripts
- [ ] Phase 10 — Reporting and cost tracking
- [ ] Phase 11 — Tests, smoke runs, and validation
- [ ] Phase 12 — README, runbook, and final review

## Chronological Log
### <entry id>
- Phase:
- Action:
- Files changed:
- Tests/checks run:
- Result:
- Next step:
```

### 1.2 `docs/TASK_BOARD.md`

Maintain a concrete task board. Use this structure:

```markdown
# Task Board

## Backlog
- [ ] ...

## In Progress
- [ ] ...

## Done
- [x] ...

## Deferred / Out of Scope
- [ ] ...
```

Move tasks between sections as work progresses. Do not leave stale status.

### 1.3 `docs/DECISIONS.md`

Record implementation decisions and assumptions. Use ADR-style entries:

```markdown
# Decisions

## DEC-001 — <title>
- Status: accepted | superseded
- Context:
- Decision:
- Rationale:
- Consequences:
```

Examples of decisions to record:

- fallback dataset loading strategy;
- JSON repair strategy;
- numeric tolerance choices;
- FinanceBench scoring simplification;
- fake/mock LLM mode for tests;
- whether a dependency is optional.

### 1.4 `docs/BLOCKERS.md`

Record every unresolved issue or external dependency problem:

```markdown
# Blockers

## Active Blockers
### BLK-001 — <title>
- Severity: low | medium | high
- Affected phase:
- Symptom:
- Root cause if known:
- Workaround attempted:
- Current status:
- What user must provide, if anything:

## Resolved Blockers
...
```

If a blocker has a reasonable workaround, implement the workaround and record it.

### 1.5 `docs/VALIDATION_LOG.md`

Record commands and outcomes:

```markdown
# Validation Log

## <entry id>
- Command:
- Purpose:
- Result: pass | fail | skipped
- Output summary:
- Follow-up:
```

Every test, lint, smoke run, or dry-run must be recorded.

### 1.6 `docs/RUNBOOK.md`

Maintain the user-facing operational runbook. It must eventually include:

- environment setup;
- API key configuration;
- dataset preparation;
- calibration;
- test evaluation;
- report generation;
- smoke-test command;
- how to resume after interruption;
- expected artifact paths;
- troubleshooting.

## 2. Development protocol

Follow this loop for every phase:

1. Read the relevant section of `finance_roundtable_lite_codex_spec.md`.
2. Update `docs/IMPLEMENTATION_PROGRESS.md` and `docs/TASK_BOARD.md` to mark the phase as in progress.
3. Inspect existing files with `rg`, `rg --files`, and targeted reads before editing.
4. Implement the smallest coherent set of files for the phase.
5. Add or update tests for the implemented behavior.
6. Run the relevant tests/checks.
7. Fix failures before moving on, unless the failure is an external blocker.
8. Update `docs/VALIDATION_LOG.md` with commands and outcomes.
9. Update `docs/DECISIONS.md` for any assumption or deviation from the spec.
10. Update `docs/BLOCKERS.md` for unresolved issues.
11. Update `docs/IMPLEMENTATION_PROGRESS.md` and `docs/TASK_BOARD.md` to close the phase.
12. Continue to the next phase unless truly blocked.

Do not rely on chat memory for progress. The progress documents must always tell a future Codex session exactly where the project stands.

## 3. Phase-by-phase implementation plan

### Phase 0 — Preflight and planning docs

Objectives:

- Confirm the spec file exists.
- Create required docs.
- Create initial task board.
- Record initial assumptions.

Actions:

1. Search for `finance_roundtable_lite_codex_spec.md` from repo root.
2. If missing, create `docs/BLOCKERS.md` with a high-severity blocker and stop with a clear request for the spec file.
3. If present, read it fully or in chunks.
4. Create the six docs listed above.
5. Create an initial phase checklist and task board.
6. Record `DEC-001` stating the spec is canonical and implementation will follow it.

Exit criteria:

- All docs exist.
- Progress says Phase 0 completed.
- Next phase clearly identified.

### Phase 1 — Repository scaffold and agent instructions

Objectives:

- Create the repository structure required by the spec.
- Add `AGENTS.md` so future agent sessions understand the project.
- Add README skeleton, requirements, config, and env example.

Actions:

1. Create directories:

```text
configs/
data_adapters/
agents/
evaluation/
roundtable/
experiments/
artifacts/cache/
artifacts/samples/
artifacts/role_outputs/
artifacts/reliability/
artifacts/predictions/
artifacts/reports/
tests/
docs/
```

2. Create Python package marker files where needed.
3. Create `AGENTS.md` with:
   - project overview;
   - setup commands;
   - test commands;
   - code style expectations;
   - no live finance data;
   - no test leakage;
   - update progress docs every phase;
   - use strict JSON for LLM role outputs.
4. Create `README.md` skeleton.
5. Create `requirements.txt` from the spec.
6. Create `.env.example` with `DEEPSEEK_API_KEY` and optional `DEEPSEEK_BASE_URL`.
7. Create `configs/experiment_standard.yaml` exactly following the spec.
8. Create `configs/prompts.yaml` or equivalent prompt template file if useful.

Exit criteria:

- Directory tree matches the spec.
- `AGENTS.md`, `README.md`, `requirements.txt`, `.env.example`, and config exist.
- Progress docs updated.

### Phase 2 — Core schemas, config, IO, logging, cache

Objectives:

- Implement foundational utilities used by all later phases.

Files to implement:

```text
data_adapters/base.py
agents/json_utils.py
roundtable/reliability.py  # only shared data structures if useful
```

Add any helper modules needed, such as:

```text
common/config.py
common/io.py
common/logging.py
common/cache.py
common/types.py
```

Actions:

1. Define `UnifiedSample` schema, preferably with Pydantic or dataclass/TypedDict.
2. Implement JSONL read/write helpers.
3. Implement deterministic sampling helpers with seed.
4. Implement safe artifact path creation.
5. Implement simple structured logging.
6. Implement cache-key hashing utility.
7. Implement JSON parsing/repair utilities:
   - direct `json.loads`;
   - strip markdown fences;
   - extract first JSON object;
   - fallback object when irreparable.

Tests:

- Add `tests/test_json_utils.py`.
- Add basic IO/schema tests if useful.

Exit criteria:

- Core utilities import cleanly.
- JSON utility tests pass.
- Progress docs updated.

### Phase 3 — Evaluation utilities and unit tests

Objectives:

- Implement normalization, numeric matching, text F1, and classification metrics.

Files:

```text
evaluation/normalize.py
evaluation/numeric_eval.py
evaluation/classification_eval.py
evaluation/text_eval.py
evaluation/financebench_eval.py
evaluation/metrics.py
```

Required behavior:

1. `normalize_text(s)`.
2. `normalize_label(s)`.
3. `extract_numbers(s)`.
4. `parse_percent_or_number(s)`.
5. Numeric matching with:
   - commas;
   - negative numbers;
   - decimals;
   - percentages;
   - percent-vs-decimal comparison;
   - thousand/million/billion scale when safe.
6. Classification scoring for `positive`, `negative`, `neutral`.
7. FiQA continuous score to label conversion:
   - `score > 0.1 -> positive`
   - `score < -0.1 -> negative`
   - otherwise `neutral`
8. Token F1.
9. FinanceBench hybrid evaluator as specified.

Tests:

```text
tests/test_normalize.py
tests/test_numeric_eval.py
tests/test_classification_eval.py
tests/test_reliability.py  # reliability can be partially stubbed until Phase 7
```

Exit criteria:

- Numeric and classification tests pass.
- Evaluators return scores in `[0, 100]`.
- Progress docs updated.

### Phase 4 — Dataset adapters and sample preparation

Objectives:

- Implement dataset loaders/adapters for the five datasets.
- Produce unified JSONL samples.
- Support both HuggingFace/datasets loading and local-file fallback where practical.

Files:

```text
data_adapters/finqa_loader.py
data_adapters/tatqa_loader.py
data_adapters/fpb_loader.py
data_adapters/fiqa_loader.py
data_adapters/financebench_loader.py
experiments/run_prepare_data.py
```

Implementation requirements:

1. Each loader returns `UnifiedSample` objects.
2. Each loader must handle dataset access failure gracefully:
   - record a clear error;
   - suggest local path/config workaround;
   - do not fabricate real benchmark results.
3. Implement a `--dry-run` or `--limit` option for smoke tests.
4. Deterministic sampling with seed 42.
5. FPB uses stratified sampling by label.
6. FiQA uses train+validation for calibration and test for test.
7. FinanceBench is test only.
8. Save all sample JSONL files listed in the spec.

Important:

- Do not use paid data.
- Do not add live finance data dependencies.
- Do not silently skip a dataset in the Standard run; if unavailable, write a blocker and fail clearly unless `--allow-missing-datasets` is explicitly set.

Tests:

- Unit tests for adapter output schema using small fake records.
- Smoke run with `--dry-run --limit 2` if possible.

Exit criteria:

- `run_prepare_data.py` exists and can run in dry mode.
- Sample files are generated when datasets are available or fake fixtures are used.
- Progress docs updated.

### Phase 5 — DeepSeek/OpenAI-compatible LLM client

Objectives:

- Implement a cached, retrying, JSON-oriented LLM client.
- Support a mock/fake mode for tests.

Files:

```text
agents/llm_client.py
```

Requirements:

1. Read API key from `.env` / environment.
2. Use an OpenAI-compatible client interface.
3. Support `DEEPSEEK_BASE_URL` override.
4. Implement `chat_json(...)`.
5. Cache every request by:
   - model;
   - temperature;
   - system prompt;
   - user prompt;
   - max tokens;
   - cache key extras.
6. Store cache in `artifacts/cache/`.
7. Retry with exponential backoff.
8. On invalid JSON:
   - attempt local repair;
   - optionally call model once to repair if API key exists;
   - otherwise return a structured fallback.
9. Implement token/cost capture if usage is returned.
10. Implement approximate token count fallback.

Tests:

- Mock client returns deterministic JSON.
- Cache key is stable.
- No API key is required for unit tests.

Exit criteria:

- LLM client imports and tests pass.
- Missing API key does not break unit tests.
- Progress docs updated.

### Phase 6 — Role prompts and role runner

Objectives:

- Implement the five role prompts.
- Implement role selection and role execution.

Files:

```text
agents/role_prompts.py
agents/role_runner.py
```

Requirements:

1. Implement shared system prompt from the spec.
2. Implement role-specific additions.
3. Implement role user prompt template.
4. Enforce strict JSON schema after parsing.
5. Normalize invalid label answers where safe.
6. Fallback object must include:
   - role;
   - task_category;
   - empty or best-effort `final_answer`;
   - `self_confidence = 0.0`;
   - risk flag describing parse/API failure.
7. Implement `select_roles(task_category)` according to config.

Tests:

- Role selection mapping works.
- Prompt rendering includes task category, context, question, role.
- Parsed role outputs conform to schema.

Exit criteria:

- Role runner works with fake LLM.
- Progress docs updated.

### Phase 7 — Calibration and reliability table

Objectives:

- Run role outputs on calibration samples.
- Evaluate each role.
- Build reliability table.

Files:

```text
roundtable/calibrate.py
roundtable/reliability.py
experiments/run_calibration.py
```

Requirements:

1. For every calibration sample:
   - select roles;
   - run role independently;
   - evaluate role `final_answer`;
   - save role outputs;
   - save score details.
2. Implement bootstrap 95% CI half-width with 1,000 samples by default.
3. Implement fallback for fewer than 20 scores.
4. Compute:

```text
mean_score
uncertainty
effective_score = clamp(mean_score - lambda * uncertainty, 0, 100)
n_samples
```

5. Save:

```text
artifacts/role_outputs/calibration_role_outputs.jsonl
artifacts/reliability/calibration_scores.jsonl
artifacts/reliability/reliability_table.csv
artifacts/reliability/reliability_table_pivot.csv
artifacts/reliability/reliability_summary.json
```

6. Implement FinanceBench proxy reliability:

```text
open_book_filing_qa = 0.5 * financial_numeric_qa + 0.5 * table_text_qa
```

with documented fallback for missing categories.

Tests:

- Mean/uncertainty/effective calculations.
- Missing category fallback.
- FinanceBench proxy.

Exit criteria:

- Calibration can run with fake LLM/small fixture.
- Reliability table is non-empty.
- Progress docs updated.

### Phase 8 — Aggregation methods

Objectives:

- Implement all four methods.

Files:

```text
roundtable/aggregate.py
roundtable/methods.py
```

Methods:

1. `single_best_role`:
   - no LLM aggregator;
   - choose highest effective role for category.
2. `unweighted_aggregator`:
   - QA: LLM aggregator without reliability;
   - classification: majority vote with deterministic tie-break.
3. `self_confidence_weighted`:
   - QA: LLM aggregator sees self-confidence only;
   - classification: sum self-confidence per label.
4. `roundtable_lite`:
   - QA: LLM aggregator sees compact reliability ranking;
   - classification: sum effective reliability per label.

Requirements:

- Classification tasks must not call an LLM aggregator.
- QA aggregator returns strict JSON.
- All methods must use the same cached role outputs for fairness.
- Deterministic tie-breaking.

Tests:

- Classification majority vote.
- Self-confidence weighted vote.
- Reliability weighted vote.
- Single best role selection.
- Prompt rendering for QA aggregators.

Exit criteria:

- All four methods implemented.
- Unit tests pass.
- Progress docs updated.

### Phase 9 — Experiment scripts

Objectives:

- Implement runnable CLI scripts for prepare/calibration/test.

Files:

```text
experiments/run_prepare_data.py
experiments/run_calibration.py
experiments/run_test.py
```

Requirements:

1. Accept `--config`.
2. Accept `--limit` or `--dry-run` for smoke testing.
3. Reuse cached role outputs when available.
4. Save all artifacts listed in the spec.
5. Do not update reliability from test results.
6. Continue sample-level failures if safe, but log them clearly.
7. For fatal dataset/config/API issues, fail clearly and update blockers.

Exit criteria:

- All scripts have CLI help.
- Smoke command works with fake/mock mode or tiny fixtures.
- Progress docs updated.

### Phase 10 — Reporting and cost tracking

Objectives:

- Generate result tables, cost summary, and final report.

Files:

```text
experiments/run_report.py
```

Potential helper files:

```text
evaluation/metrics.py
common/cost.py
```

Requirements:

1. Read detailed test scores.
2. Compute mean score by method/dataset/category.
3. Compute FPB/FiQA accuracy and macro F1.
4. Compute FinQA/TAT-QA numeric accuracy or score.
5. Compute FinanceBench auxiliary metrics with cautious language.
6. Produce:

```text
artifacts/reports/final_report.md
artifacts/reports/final_report_tables.csv
artifacts/reports/cost_summary.csv
```

7. Include sections:
   - setup;
   - dataset sizes;
   - reliability table;
   - main results;
   - win/loss/CI table where feasible;
   - FinanceBench qualitative examples;
   - error analysis;
   - cost summary;
   - limitations.

Exit criteria:

- Report script can run on fake/smoke outputs.
- Progress docs updated.

### Phase 11 — Tests, smoke runs, and validation

Objectives:

- Make the project robust enough for the user to run.

Actions:

1. Run all unit tests.
2. Run `python experiments/run_prepare_data.py --help`.
3. Run `python experiments/run_calibration.py --help`.
4. Run `python experiments/run_test.py --help`.
5. Run `python experiments/run_report.py --help`.
6. Run smoke pipeline with tiny fixture or `--dry-run --limit 2`, preferably without requiring a real API key.
7. Fix failures.
8. Record all commands in `docs/VALIDATION_LOG.md`.

Exit criteria:

- Tests pass or documented blockers exist.
- Smoke pipeline produces artifacts.
- Progress docs updated.

### Phase 12 — README, runbook, and final review

Objectives:

- Make the repository usable by the user.

Actions:

1. Finalize `README.md`:
   - overview;
   - not investment advice;
   - no live trading;
   - datasets;
   - setup;
   - run commands;
   - artifacts;
   - troubleshooting.
2. Finalize `docs/RUNBOOK.md`.
3. Finalize progress docs.
4. Review code for:
   - test leakage;
   - hidden live data use;
   - missing cache;
   - missing error handling;
   - brittle JSON parsing;
   - overly tight token caps;
   - overclaims about FinanceBench.
5. Run final tests/smoke checks.

Exit criteria:

- User can follow README/RUNBOOK to run the Standard experiment.
- `docs/IMPLEMENTATION_PROGRESS.md` says completed or lists explicit blockers.
- Final response summarizes what was implemented, commands run, tests passed, and any blockers.

## 4. Error-handling policy

When you encounter a problem:

1. Diagnose it.
2. Decide whether it is:
   - code bug;
   - environment issue;
   - missing API key;
   - missing dataset access;
   - ambiguous spec point;
   - true blocker.
3. If it is a code bug, fix it and test again.
4. If it is an environment or dataset issue, implement a documented fallback if possible.
5. If a fallback is implemented, record it in `docs/DECISIONS.md`.
6. If blocked, record it in `docs/BLOCKERS.md` and proceed with independent phases if possible.
7. Do not fabricate benchmark data or claim a full experiment ran when it did not.

## 5. Data access and cost policy

1. Prefer public/free datasets and HuggingFace `datasets` where available.
2. Add local-file override options for users who download datasets manually.
3. Do not require paid data APIs.
4. Do not call external market/current data APIs.
5. Implement `--dry-run` and `--limit` options to reduce cost while testing.
6. Classification aggregation must be done in code, not by LLM, to reduce cost.
7. Cache all LLM calls.
8. Unit tests must not require paid API calls.

## 6. Coding style

1. Python implementation.
2. Keep modules small and testable.
3. Prefer clear dataclasses/Pydantic models for schemas.
4. Avoid broad `except Exception` unless logging and returning structured failure details.
5. Avoid hidden global state.
6. Use deterministic seed from config.
7. Use type hints.
8. Write concise comments only where helpful.
9. Do not introduce unnecessary heavy dependencies.
10. Reuse utilities rather than duplicating normalization/scoring logic.

## 7. Final deliverable requirements

At the end, the repository must include:

```text
1. Runnable Python project scaffold.
2. `AGENTS.md`.
3. Six persistent progress/operations docs.
4. Dataset adapters for FinQA, TAT-QA, FPB, FiQA-SA, FinanceBench.
5. Role-agent prompt/runner system for five roles.
6. DeepSeek/OpenAI-compatible cached LLM client.
7. Automatic evaluators.
8. Calibration pipeline.
9. Reliability table builder.
10. Four method implementations.
11. Test pipeline.
12. Report generator.
13. Unit tests.
14. README and runbook.
```

The required command sequence must work or fail with clear documented blockers:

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

Also provide a smoke-test path that does not require expensive API calls, for example:

```bash
python experiments/run_prepare_data.py --config configs/experiment_standard.yaml --dry-run --limit 2
python experiments/run_calibration.py --config configs/experiment_standard.yaml --dry-run --limit 2
python experiments/run_test.py --config configs/experiment_standard.yaml --dry-run --limit 2
python experiments/run_report.py --config configs/experiment_standard.yaml
```

## 8. First action now

Start by executing Phase 0:

1. Locate and read `finance_roundtable_lite_codex_spec.md`.
2. Create/update the six progress docs.
3. Create the initial task board.
4. Record the initial decisions and any blockers.
5. Then proceed phase by phase until implementation is complete or a true blocker is reached.

Do not stop after planning. Implement, test, document progress, and continue.
