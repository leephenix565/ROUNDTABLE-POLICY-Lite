# Blockers

## Active Blockers

None.

## Resolved Blockers

### BLK-001 - Real API run blocked: `DEEPSEEK_API_KEY` not visible
- Severity: high
- Affected phase: Real Standard Execution, DeepSeek API ping, real calibration, real test evaluation
- Symptom: `DEEPSEEK_API_KEY present: no`; `.env` did not exist in the repository root; process, user, and machine environment scopes did not expose `DEEPSEEK_API_KEY` to the current PowerShell session.
- Root cause if known: The key was not visible to this Codex process.
- Workaround attempted: Checked process environment, PowerShell user/machine scopes, and `.env` presence without printing any secret value.
- Current status: resolved for this session by injecting the user-supplied secret into subprocess environment only; not persisted to repo files, docs, logs, artifacts, or cache.
- What user must provide, if anything: For future sessions, make `DEEPSEEK_API_KEY` visible to the process via environment or repository-root `.env`; do not paste the key in chat.

### BLK-002 - HuggingFace FinQA custom script compatibility
- Severity: high
- Affected phase: Phase 4, Real Standard data preparation
- Symptom: Newer `datasets` versions could not load FinQA custom dataset scripts.
- Root cause if known: `datasets` 3+/4+ removed support for loading dataset scripts.
- Workaround attempted: Pinned `datasets>=2.18.0,<3.0.0` and retried candidates with `trust_remote_code=True` only when required by the loader.
- Current status: resolved; FinQA prepared 500 calibration and 500 test samples.
- What user must provide, if anything: None.

### BLK-003 - HuggingFace TAT-QA Arrow conversion failure
- Severity: high
- Affected phase: Phase 4, Real Standard data preparation
- Symptom: `next-tat/TAT-QA` failed through `datasets` Arrow conversion because nested `questions` records mixed list and non-list values.
- Root cause if known: The dataset structure is not directly compatible with the installed HuggingFace `datasets` conversion path.
- Workaround attempted: Added a raw HuggingFace Hub JSON fallback using `tatqa_dataset_train.json` and `tatqa_dataset_dev.json`.
- Current status: resolved; TAT-QA prepared 500 calibration and 500 test samples.
- What user must provide, if anything: None.

### BLK-004 - Long-running full Standard test needed batching
- Severity: medium
- Affected phase: Real Standard test evaluation
- Symptom: A large single test run exceeded tool timeout while subprocess work continued.
- Root cause if known: Full Standard QA aggregation and role inference require many real API calls.
- Workaround attempted: Added resumable append-only execution with `--max-new-samples`, stopped stale experiment subprocesses, and resumed from completed JSONL rows without redoing successful calls.
- Current status: resolved; full Standard test completed with 2,300 scored samples.
- What user must provide, if anything: None.

### BLK-005 - Secret accidentally present in `.env.example`
- Severity: high
- Affected phase: Final validation
- Symptom: Repository-wide secret scan found the supplied DeepSeek key in `.env.example`.
- Root cause if known: Earlier scaffold state had a concrete key in the example environment file instead of a placeholder.
- Workaround attempted: Replaced the value with `replace_with_your_deepseek_api_key` and reran a repository-wide scan.
- Current status: resolved; follow-up scan found zero occurrences of the supplied key in repo files, docs, artifacts, cache, or logs.
- What user must provide, if anything: Rotate the exposed key if this repository was ever shared outside the local machine.
