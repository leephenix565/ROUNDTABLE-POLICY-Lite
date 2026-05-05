# Validation Log

## VAL-001
- Command: `Test-Path .\finance_roundtable_lite_codex_spec.md`
- Purpose: Confirm the canonical specification file exists before implementation.
- Result: pass
- Output summary: Returned `True`.
- Follow-up: Read the specification and created progress docs.

## VAL-002
- Command: `rg --files`
- Purpose: Inspect existing repository files.
- Result: fail
- Output summary: `rg.exe` could not run because access was denied in this environment.
- Follow-up: Use PowerShell `Get-ChildItem` and `Select-String` as fallback inspection tools.

## VAL-003
- Command: `Get-ChildItem -Recurse -File`
- Purpose: Verify Phase 1 scaffold files were created.
- Result: pass
- Output summary: Listed expected root files, config files, docs, package markers, and source directories.
- Follow-up: Proceed to Phase 2 utility implementation.

## VAL-004
- Command: `python -m pytest tests/test_json_utils.py tests/test_io_schema.py`
- Purpose: Run Phase 2 JSON and schema tests with the default interpreter.
- Result: fail
- Output summary: Default interpreter is Python 3.7.5 and does not have pytest installed.
- Follow-up: Locate a Python 3.10+ runtime and document the runtime requirement.

## VAL-005
- Command: `D:\anaconda3\python.exe -m pytest tests/test_json_utils.py tests/test_io_schema.py`
- Purpose: Run Phase 2 JSON and schema tests with a compatible Python runtime.
- Result: pass
- Output summary: 7 tests passed on Python 3.12.7.
- Follow-up: Continue to Phase 3.

## VAL-006
- Command: `D:\anaconda3\python.exe -m pytest tests/test_json_utils.py tests/test_io_schema.py tests/test_normalize.py tests/test_numeric_eval.py tests/test_classification_eval.py tests/test_text_eval.py tests/test_financebench_eval.py tests/test_reliability.py`
- Purpose: Run Phase 2-3 unit tests after implementing evaluators.
- Result: fail
- Output summary: 27 tests passed and `test_normalized_exact_match` failed because sentence punctuation was preserved as a decimal point.
- Follow-up: Tightened `normalize_text` so periods are preserved only when followed by a digit.

## VAL-007
- Command: `D:\anaconda3\python.exe -m pytest tests/test_json_utils.py tests/test_io_schema.py tests/test_normalize.py tests/test_numeric_eval.py tests/test_classification_eval.py tests/test_text_eval.py tests/test_financebench_eval.py tests/test_reliability.py`
- Purpose: Re-run Phase 2-3 unit tests after normalization fix.
- Result: pass
- Output summary: 28 tests passed.
- Follow-up: Continue to Phase 4.

## VAL-008
- Command: `D:\anaconda3\python.exe -m pytest tests/test_data_adapters.py`
- Purpose: Validate dataset adapter conversion helpers and dry-run fixtures.
- Result: pass
- Output summary: 4 tests passed.
- Follow-up: Run prepare-data CLI checks.

## VAL-009
- Command: `D:\anaconda3\python.exe -m py_compile data_adapters\common.py data_adapters\finqa_loader.py data_adapters\tatqa_loader.py data_adapters\fpb_loader.py data_adapters\fiqa_loader.py data_adapters\financebench_loader.py experiments\run_prepare_data.py`
- Purpose: Compile Phase 4 dataset adapter modules and the data preparation script.
- Result: pass
- Output summary: No syntax errors.
- Follow-up: Run prepare-data help and dry-run smoke.

## VAL-010
- Command: `D:\anaconda3\python.exe experiments\run_prepare_data.py --help`
- Purpose: Verify the data preparation CLI is available.
- Result: pass
- Output summary: Help text displayed expected options.
- Follow-up: Run dry-run sample generation.

## VAL-011
- Command: `D:\anaconda3\python.exe experiments\run_prepare_data.py --config configs\experiment_standard.yaml --dry-run --limit 2`
- Purpose: Generate tiny fixture sample artifacts without external datasets.
- Result: pass
- Output summary: Created 8 calibration samples and 10 test samples across required dataset files.
- Follow-up: Continue to Phase 5.

## VAL-012
- Command: `D:\anaconda3\python.exe -m pytest tests/test_llm_client.py tests/test_json_utils.py`
- Purpose: Validate DeepSeek/OpenAI-compatible LLM client mock mode, cache key stability, cache reuse, and missing API-key fallback.
- Result: pass
- Output summary: 9 tests passed.
- Follow-up: Continue to Phase 6.

## VAL-013
- Command: `D:\anaconda3\python.exe -m pytest tests/test_role_runner.py tests/test_llm_client.py`
- Purpose: Validate role selection, prompt rendering, role runner normalization, and mock LLM integration.
- Result: pass
- Output summary: 7 tests passed.
- Follow-up: Continue to Phase 7.

## VAL-014
- Command: `D:\anaconda3\python.exe -m pytest tests/test_reliability.py tests/test_calibrate.py`
- Purpose: Validate reliability calculations, proxy rows, persistence, and calibration pipeline with mock LLM.
- Result: pass
- Output summary: 7 tests passed.
- Follow-up: Run calibration CLI checks.

## VAL-015
- Command: `D:\anaconda3\python.exe -m py_compile roundtable\reliability.py roundtable\calibrate.py experiments\run_calibration.py`
- Purpose: Compile Phase 7 modules.
- Result: pass
- Output summary: No syntax errors.
- Follow-up: Run calibration help and dry-run.

## VAL-016
- Command: `D:\anaconda3\python.exe experiments\run_calibration.py --help`
- Purpose: Verify calibration CLI is available.
- Result: pass
- Output summary: Help text displayed expected options.
- Follow-up: Run dry-run calibration.

## VAL-017
- Command: `D:\anaconda3\python.exe -m pytest tests/test_numeric_eval.py tests/test_calibrate.py`
- Purpose: Validate scientific-notation numeric parsing fix found during calibration smoke.
- Result: pass
- Output summary: 8 tests passed.
- Follow-up: Re-run calibration dry-run.

## VAL-018
- Command: `D:\anaconda3\python.exe experiments\run_calibration.py --config configs\experiment_standard.yaml --dry-run --limit 2`
- Purpose: Build reliability artifacts from dry-run calibration samples using mock LLM.
- Result: pass
- Output summary: Created 8 role outputs, 8 score rows, and 8 reliability rows including FinanceBench proxy rows.
- Follow-up: Continue to Phase 8.

## VAL-019
- Command: `D:\anaconda3\python.exe -m pytest tests/test_aggregate.py`
- Purpose: Validate classification aggregation, reliability weighting, single-best role selection, and QA aggregator prompt rendering.
- Result: pass
- Output summary: 6 tests passed.
- Follow-up: Compile aggregation modules.

## VAL-020
- Command: `D:\anaconda3\python.exe -m py_compile roundtable\aggregate.py roundtable\methods.py`
- Purpose: Compile Phase 8 aggregation modules.
- Result: pass
- Output summary: No syntax errors.
- Follow-up: Continue to Phase 9.

## VAL-021
- Command: `D:\anaconda3\python.exe -m py_compile experiments\run_test.py`
- Purpose: Compile test experiment script.
- Result: pass
- Output summary: No syntax errors.
- Follow-up: Run test CLI help.

## VAL-022
- Command: `D:\anaconda3\python.exe experiments\run_test.py --help`
- Purpose: Verify test evaluation CLI is available.
- Result: pass
- Output summary: Help text displayed expected options.
- Follow-up: Run dry-run test evaluation.

## VAL-023
- Command: `D:\anaconda3\python.exe experiments\run_test.py --config configs\experiment_standard.yaml --dry-run --limit 2 --no-reuse-role-outputs`
- Purpose: Run smoke test evaluation from fixture test samples and frozen dry-run reliability table.
- Result: pass
- Output summary: Processed 2 test samples, 8 role outputs, and 8 method predictions; wrote per-method predictions and score summaries.
- Follow-up: Continue to Phase 10.

## VAL-024
- Command: `D:\anaconda3\python.exe -m py_compile experiments\run_report.py`
- Purpose: Compile reporting script.
- Result: pass
- Output summary: No syntax errors.
- Follow-up: Run report CLI help.

## VAL-025
- Command: `D:\anaconda3\python.exe experiments\run_report.py --help`
- Purpose: Verify reporting CLI is available.
- Result: pass
- Output summary: Help text displayed expected options.
- Follow-up: Generate report from smoke test outputs.

## VAL-026
- Command: `D:\anaconda3\python.exe experiments\run_report.py --config configs\experiment_standard.yaml`
- Purpose: Generate final report, final tables, and cost summary from smoke outputs.
- Result: pass
- Output summary: Created `final_report.md`, `final_report_tables.csv`, and `cost_summary.csv`.
- Follow-up: Continue to Phase 11.

## VAL-027
- Command: `D:\anaconda3\python.exe -m pytest`
- Purpose: Run the full unit test suite.
- Result: pass
- Output summary: 49 tests passed.
- Follow-up: Run CLI help checks.

## VAL-028
- Command: `D:\anaconda3\python.exe experiments\run_prepare_data.py --help`; `D:\anaconda3\python.exe experiments\run_calibration.py --help`; `D:\anaconda3\python.exe experiments\run_test.py --help`; `D:\anaconda3\python.exe experiments\run_report.py --help`
- Purpose: Verify all experiment CLIs expose help.
- Result: pass
- Output summary: All four scripts displayed expected help text.
- Follow-up: Run end-to-end smoke pipeline.

## VAL-029
- Command: `D:\anaconda3\python.exe experiments\run_prepare_data.py --config configs\experiment_standard.yaml --dry-run --limit 2`; `D:\anaconda3\python.exe experiments\run_calibration.py --config configs\experiment_standard.yaml --dry-run --limit 2`; `D:\anaconda3\python.exe experiments\run_test.py --config configs\experiment_standard.yaml --dry-run --limit 2`; `D:\anaconda3\python.exe experiments\run_report.py --config configs\experiment_standard.yaml`
- Purpose: Run the required no-cost smoke pipeline.
- Result: pass
- Output summary: Prepared 8 calibration and 10 test fixture samples; built 8 reliability rows; generated 8 predictions for 2 limited test samples; generated report artifacts.
- Follow-up: Finalize README and runbook in Phase 12.

## VAL-030
- Command: Expected-file presence check; secret-pattern scan; `Get-Content .\docs\BLOCKERS.md`
- Purpose: Final review for deliverable completeness, accidental API key persistence, and unresolved blockers.
- Result: pass
- Output summary: All expected implementation files are present; secret-pattern scan found 0 matches; `docs/BLOCKERS.md` lists no active blockers.
- Follow-up: Mark implementation complete.

## VAL-031
- Command: Artifact inspection under `artifacts/`; sample summary and role-output checks.
- Purpose: Determine whether existing artifacts are smoke or real Standard outputs.
- Result: pass
- Output summary: Existing artifacts were dry-run smoke outputs: `sample_summary.json` contained `dry_run: true` and `limit: 2`; role outputs contained `mock_mode`.
- Follow-up: Move existing generated artifacts to `artifacts/smoke/` and use `artifacts/standard/` for real Standard outputs.

## VAL-032
- Command: Move files from `artifacts/{cache,samples,role_outputs,reliability,predictions,reports}` to matching `artifacts/smoke/*` folders and create `artifacts/standard/*` folders.
- Purpose: Separate smoke artifacts from future Standard artifacts.
- Result: pass
- Output summary: Smoke artifacts were archived under `artifacts/smoke/`; Standard directories were created.
- Follow-up: Update Standard config paths.

## VAL-033
- Command: `DEEPSEEK_API_KEY` visibility checks via dotenv, process env, user env, and machine env.
- Purpose: Verify whether real API execution can proceed without printing secrets.
- Result: fail
- Output summary: `DEEPSEEK_API_KEY present: no`; `.env` does not exist; process/user/machine scopes did not expose the key.
- Follow-up: User supplied the key in chat; use current-session subprocess injection only and do not persist it.

## VAL-034
- Command: TradingAgents checks: repository file search, config/requirements search, Python import check, and `D:\anaconda3\python.exe -m pip show tradingagents`
- Purpose: Determine whether official TradingAgents is downloaded, installed, configured, or imported.
- Result: pass
- Output summary: No official TradingAgents clone/submodule found; `tradingagents` import missing; pip package not found; requirements/config do not depend on it.
- Follow-up: Record decision that official TradingAgents is optional and not a blocker for this Lite experiment.

## VAL-035
- Command: `D:\anaconda3\python.exe -m pip install -r requirements.txt`
- Purpose: Install runtime dependencies needed for real public dataset loading and real experiment execution.
- Result: pass
- Output summary: Installed required packages. A dependency warning noted that `streamlit` expects `rich<14`; this project does not use Streamlit.
- Follow-up: Run real data preparation.

## VAL-036
- Command: Real DeepSeek API ping using configured model, JSON mode, and non-thinking request body.
- Purpose: Verify API key visibility in the subprocess, `deepseek-v4-flash` validity, disabled thinking mode, JSON parsing, and usage capture.
- Result: pass
- Output summary: `DEEPSEEK_API_KEY present: yes`; API connection succeeded; response JSON parsed; usage/cost metadata was captured. The key was not printed or written to repo files.
- Follow-up: Run real Standard data preparation.

## VAL-037
- Command: `D:\anaconda3\python.exe experiments\run_prepare_data.py --config configs\experiment_standard.yaml`
- Purpose: Prepare real Standard benchmark samples, not dry-run fixtures.
- Result: pass
- Output summary: Prepared 3,063 calibration samples and 2,300 test samples: FinQA 500/500, TAT-QA 500/500, FinancialPhraseBank 1000/1000, FiQA-SA 1063/150, FinanceBench 0/150.
- Follow-up: Run real API sanity checks.

## VAL-038
- Command: `D:\anaconda3\python.exe experiments\run_calibration.py --config configs\experiment_standard.yaml --limit 3`; `D:\anaconda3\python.exe experiments\run_test.py --config configs\experiment_standard.yaml --limit 3 --no-reuse-role-outputs`; `D:\anaconda3\python.exe experiments\run_report.py --config configs\experiment_standard.yaml`
- Purpose: Run a real API sanity check before full Standard execution; no dry-run mode and no mock LLM.
- Result: pass
- Output summary: Real role outputs parsed, reliability table generated, all four methods ran, report generated, and repeated calibration sanity calls hit cache.
- Follow-up: Run full calibration.

## VAL-039
- Command: Batched `D:\anaconda3\python.exe experiments\run_calibration.py --config configs\experiment_standard.yaml --max-new-outputs ...`
- Purpose: Complete full Standard calibration with resumable append-only outputs.
- Result: pass
- Output summary: Completed 10,189 calibration role outputs and 10,189 calibration score rows. Reliability table contains 19 rows. Seven calibration role outputs used structured fallback after parse/API failure.
- Follow-up: Run full Standard test evaluation with frozen reliability table.

## VAL-040
- Command: Batched `D:\anaconda3\python.exe experiments\run_test.py --config configs\experiment_standard.yaml --max-new-samples ...`
- Purpose: Complete full Standard test evaluation without updating reliability from test data.
- Result: pass
- Output summary: Completed 2,300 scored test samples, 8,050 test role outputs, and 9,200 method predictions. Fourteen test role outputs used structured fallback after parse/API failure.
- Follow-up: Generate final report.

## VAL-041
- Command: `D:\anaconda3\python.exe experiments\run_report.py --config configs\experiment_standard.yaml`
- Purpose: Generate final Standard report tables and cost summary from completed detailed scores.
- Result: pass
- Output summary: Generated `artifacts/standard/reports/final_report.md` with status `full_standard`, plus `final_report_tables.csv` and `cost_summary.csv`.
- Follow-up: Run full unit tests.

## VAL-042
- Command: `D:\anaconda3\python.exe -m pytest`
- Purpose: Validate repository tests after real Standard execution changes.
- Result: pass
- Output summary: 49 tests passed.
- Follow-up: Finalize docs and answer.

## VAL-043
- Command: Repository-wide scan for the supplied DeepSeek secret string after final docs/report generation.
- Purpose: Ensure the API key was not persisted in repo files, docs, logs, artifacts, cache, or example env files.
- Result: fail then pass
- Output summary: Initial scan found the key in `.env.example`; it was replaced with a placeholder. Follow-up repository-wide scan found 0 matches.
- Follow-up: Keep `.env.example` placeholder-only and keep real keys in local environment or untracked `.env` only.

## VAL-044
- Command: `D:\anaconda3\python.exe -m pytest`; repository-wide supplied-secret scan.
- Purpose: Final verification after `.env.example` remediation and documentation updates.
- Result: pass
- Output summary: 49 tests passed; supplied-secret scan found 0 matches.
- Follow-up: None.

## VAL-045
- Command: v2 audit reads for README, AGENTS, Standard config, runbook/progress docs, decisions, validation log, final Standard report, reliability table, objective sample JSONL, objective role-output JSONL, and v1 detailed scores.
- Purpose: Confirm Objective v2 can reuse v1 artifacts and avoid new role-agent calls.
- Result: pass
- Output summary: FinQA and TAT-QA each have 500 calibration samples, 500 test samples, and complete 4-role outputs for calibration/test. v1 objective baselines are FinQA `single_best_role=34.0`, `roundtable_lite=31.4`; TAT-QA `single_best_role=75.7551`, `roundtable_lite=73.5366`.
- Follow-up: Implement objective v2 code and tests.

## VAL-046
- Command: `D:\anaconda3\python.exe -m pytest tests/test_objective_normalize.py tests/test_objective_methods.py`; `D:\anaconda3\python.exe -m pytest`
- Purpose: Validate objective normalization/method unit tests and the full suite after v2 implementation.
- Result: pass
- Output summary: 13 focused objective tests passed; full suite passed with 62 tests.
- Follow-up: Run objective v2 limit-20 smoke.

## VAL-047
- Command: `D:\anaconda3\python.exe experiments\run_objective_v2.py --config configs\experiment_standard.yaml --limit 20`
- Purpose: Run objective v2 smoke on 20 FinQA and 20 TAT-QA test samples without new role-agent calls.
- Result: fail
- Output summary: Failed before scoring because sorting objective reliability grouped keys compared `None` and `str`.
- Follow-up: Add deterministic sort key that normalizes `None` to empty string and rerun.

## VAL-048
- Command: `D:\anaconda3\python.exe -m pytest tests/test_objective_methods.py tests/test_objective_normalize.py`; `D:\anaconda3\python.exe experiments\run_objective_v2.py --config configs\experiment_standard.yaml --limit 20`
- Purpose: Validate the sort-key fix and rerun objective v2 smoke.
- Result: pass
- Output summary: 13 focused tests passed. Limit-20 objective smoke completed with 40 test samples, 160 predictions, and `llm_calls_used=0`.
- Follow-up: Run full objective v2.

## VAL-049
- Command: `D:\anaconda3\python.exe experiments\run_objective_v2.py --config configs\experiment_standard.yaml`
- Purpose: Run full objective v2 on FinQA and TAT-QA using existing v1 role outputs.
- Result: pass
- Output summary: Completed 1,000 test samples and 4,000 predictions under `artifacts/objective_v2/`. No new DeepSeek calls were used. Best v2 method was `objective_single_best_normalized`: FinQA 35.2 and TAT-QA 76.1954.
- Follow-up: Run final full pytest.

## VAL-050
- Command: `D:\anaconda3\python.exe -m pytest`
- Purpose: Final validation after objective v2 full run.
- Result: pass
- Output summary: 62 tests passed.
- Follow-up: Final answer.

## VAL-051
- Command: `D:\anaconda3\python.exe -m py_compile roundtable\objective_normalize.py roundtable\objective_methods.py experiments\run_objective_v2.py`; repository-wide supplied-secret scan.
- Purpose: Compile objective v2 modules and confirm the supplied DeepSeek key was not persisted after v2 artifacts/docs were generated.
- Result: pass
- Output summary: Objective v2 modules compiled; supplied-secret scan found 0 matches.
- Follow-up: None.

## VAL-052
- Command: `D:\anaconda3\python.exe -m py_compile experiments\run_objective_v2.py roundtable\objective_methods.py roundtable\objective_normalize.py`; `D:\anaconda3\python.exe -m pytest tests/test_objective_methods.py tests/test_objective_normalize.py`; `D:\anaconda3\python.exe experiments\run_objective_v2.py --config configs\experiment_standard.yaml`; `D:\anaconda3\python.exe -m pytest`
- Purpose: Validate the optional constrained LLM adjudicator code path wiring while keeping default v2 execution deterministic and no-API.
- Result: pass
- Output summary: Compile passed; 13 focused tests passed; full objective v2 reran with 1,000 samples, 4,000 predictions, and `llm_calls_used=0`; full suite passed with 62 tests.
- Follow-up: None.

## VAL-053
- Command: Repository-wide supplied-secret scan.
- Purpose: Confirm v2 code, docs, and artifacts did not persist the supplied DeepSeek key.
- Result: pass
- Output summary: Supplied-secret scan found 0 matches.
- Follow-up: None.
