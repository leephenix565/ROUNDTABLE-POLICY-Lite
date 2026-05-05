# Finance ROUNDTABLE POLICY Lite — Codex Implementation Specification

## 0. One-line objective

Build a low-cost, offline financial QA benchmark system that uses **TradingAgents-style financial role agents** as independent proposers, learns a **role × task-category reliability table** from public benchmark calibration data, and evaluates a simplified **Finance ROUNDTABLE POLICY Lite** aggregator against a small set of baselines.

This project does **not** run the original TradingAgents trading pipeline, debate pipeline, risk debate, trader execution, or portfolio execution logic. It only reuses the idea of pre-defined financial roles.

---

## 1. Scope

### 1.1 In scope

Implement an offline evaluation framework using:

- Model: `deepseek-v4-flash`, preferably non-thinking mode.
- Agent roles: 5 TradingAgents-style financial roles.
- Datasets, Standard version:
  - FinQA: 500 calibration + 500 test.
  - TAT-QA: 500 calibration + 500 test.
  - Financial PhraseBank: 1,000 calibration + 1,000 test.
  - FiQA-SA: train + validation as calibration, test as test.
  - FinanceBench open-source sample: 150 held-out examples only.
- Methods to compare:
  1. `single_best_role`
  2. `unweighted_aggregator`
  3. `self_confidence_weighted`
  4. `roundtable_lite`
- Automatic evaluation where possible.
- Caching of all LLM calls.
- Reproducible deterministic sampling.
- Final experiment report with tables and saved JSON/CSV artifacts.

### 1.2 Out of scope

Do **not** implement in the first version:

- Live market data.
- yfinance / Alpha Vantage / FMP usage.
- Actual trading decisions.
- Full TradingAgents graph execution.
- Bull/Bear debate.
- Risk debate.
- Portfolio execution.
- LLM grader committee.
- Fine-tuning.
- Reinforcement learning.
- Test-time reliability-table updates.
- Long report generation.
- Human expert grading.

---

## 2. Conceptual mapping from original ROUNDTABLE POLICY to this project

Original ROUNDTABLE POLICY has three core phases:

1. Proposition Phase: multiple player agents independently answer the same task.
2. Backward Phase: grader agents evaluate each player and update a confidence-weight table.
3. Inference Phase: a fusion agent uses player answers plus the confidence-weight table to produce a final answer.

Finance ROUNDTABLE POLICY Lite keeps this structure but simplifies the Backward Phase.

| Original ROUNDTABLE POLICY | Finance ROUNDTABLE POLICY Lite |
|---|---|
| Player agents are multiple LLMs | Player agents are 5 financial roles |
| ScienceEval / ScienceNarrative | FinQA / TAT-QA / FPB / FiQA-SA / FinanceBench |
| AI grader committee | Benchmark automatic evaluator |
| LLM-generated score ± uncertainty | Mean benchmark score ± bootstrap CI |
| Confidence-weight table | Role × task-category reliability table |
| Fusion agent | Roundtable-Lite aggregator |
| Debate not required | Debate disabled |
| No fine-tuning | No fine-tuning |

The central hypothesis:

> Different financial roles are reliable on different task categories. A final aggregator that knows each role’s historical reliability by category should outperform an unweighted aggregator, self-confidence weighting, and a single-best-role baseline.

---

## 3. High-level architecture

```text
Public offline datasets
        |
        v
Dataset adapters
        |
        v
Unified sample schema
        |
        v
TradingAgents-style role pool
  - Fundamental Analyst
  - News/Evidence Analyst
  - Sentiment Analyst
  - Numeric Checker
  - Risk Analyst
        |
        v
Calibration pipeline
  role answers -> automatic evaluator -> reliability table
        |
        v
Test pipeline
  role answers + reliability table -> final method output
        |
        v
Evaluation pipeline
  final predictions -> metrics -> report
```

---

## 4. Standard experiment design

### 4.1 Datasets

Use exactly these datasets in the first complete version.

#### 4.1.1 FinQA

Purpose: financial numerical reasoning over structured and unstructured evidence.

Use:

- Calibration: 500 examples sampled from train split.
- Test: 500 examples sampled from dev split or another public gold split.

Task category:

```text
financial_numeric_qa
```

Main metrics:

- numeric accuracy
- exact normalized answer match where applicable

#### 4.1.2 TAT-QA

Purpose: table-text hybrid financial question answering.

Use:

- Calibration: 500 examples sampled from train split.
- Test: 500 examples sampled from dev split or another public gold split.

Task category:

```text
table_text_qa
```

Main metrics:

- exact match / F1 if official evaluator is available
- numeric accuracy
- scale-aware numeric match

#### 4.1.3 Financial PhraseBank

Purpose: financial sentiment classification.

Use:

- 1,000 calibration examples.
- 1,000 test examples.
- Use stratified sampling by label.
- Seed must be fixed.
- Prefer the standard all-agreement or high-agreement subset if available; otherwise use the common full configuration.

Task category:

```text
sentiment_cls
```

Main metrics:

- accuracy
- macro F1
- class-wise F1

#### 4.1.4 FiQA-SA

Purpose: target/aspect-based financial sentiment.

Use:

- Calibration: train + validation.
- Test: official test split.

Task category:

```text
aspect_sentiment_cls
```

Simplification:

The raw score may be continuous from negative to positive. Convert to three classes:

```text
score > 0.1   -> positive
score < -0.1  -> negative
otherwise     -> neutral
```

Main metrics:

- accuracy
- macro F1

#### 4.1.5 FinanceBench open sample

Purpose: evidence-grounded open-book financial QA.

Use:

- 150 open-source samples as held-out test.
- Do not use for calibration in the first version.

Task category:

```text
open_book_filing_qa
```

Main metrics:

- token F1 against reference answer
- numeric match when answer contains a number
- evidence overlap if evidence strings are available
- qualitative saved examples

Important: since FinanceBench is not used for calibration, use a proxy reliability vector for this category:

```text
R(role, open_book_filing_qa)
= 0.5 * R(role, financial_numeric_qa)
+ 0.5 * R(role, table_text_qa)
```

If a role has missing reliability in either category, average over available categories. If no reliability exists, use the global mean reliability for that role.

---

## 5. Five role agents

Do not run the full TradingAgents graph. Implement a local role-pool mode that uses these five role prompts.

### 5.1 Role 1: Fundamental Analyst

Purpose:

- financial statements
- business fundamentals
- accounting context
- revenue, margin, balance sheet, cash flow reasoning
- company filing QA

Best expected categories:

- `financial_numeric_qa`
- `table_text_qa`
- `open_book_filing_qa`

### 5.2 Role 2: News/Evidence Analyst

Purpose:

- extract relevant facts from provided text
- identify evidence spans
- summarize the source context
- avoid unsupported claims

Best expected categories:

- `open_book_filing_qa`
- `table_text_qa`
- sentiment tasks as secondary role

### 5.3 Role 3: Sentiment Analyst

Purpose:

- classify financial sentiment
- identify investor-perspective tone
- handle target/aspect-specific sentiment

Best expected categories:

- `sentiment_cls`
- `aspect_sentiment_cls`

### 5.4 Role 4: Numeric Checker

This role is adapted from TradingAgents’ Technical Analyst idea, but for offline QA it should be a quantitative/numeric checker, not a chart analyst.

Purpose:

- recompute arithmetic
- check scale, units, percentages, millions/billions
- verify formulas
- return concise numeric answer

Best expected categories:

- `financial_numeric_qa`
- `table_text_qa`

### 5.5 Role 5: Risk Analyst

Purpose:

- identify uncertainty
- detect missing assumptions
- detect unit mismatch
- detect unsupported answer
- avoid overconfident conclusions

Best expected categories:

- `open_book_filing_qa`
- `financial_numeric_qa`
- `table_text_qa`
- secondary role in sentiment tasks

---

## 6. Role selection by task category

Do not call every role on every dataset if not needed. Use this mapping.

```python
ROLE_SELECTION = {
    "financial_numeric_qa": [
        "fundamental_analyst",
        "news_evidence_analyst",
        "numeric_checker",
        "risk_analyst",
    ],
    "table_text_qa": [
        "fundamental_analyst",
        "news_evidence_analyst",
        "numeric_checker",
        "risk_analyst",
    ],
    "open_book_filing_qa": [
        "fundamental_analyst",
        "news_evidence_analyst",
        "numeric_checker",
        "risk_analyst",
    ],
    "sentiment_cls": [
        "sentiment_analyst",
        "news_evidence_analyst",
        "risk_analyst",
    ],
    "aspect_sentiment_cls": [
        "sentiment_analyst",
        "news_evidence_analyst",
        "risk_analyst",
    ],
}
```

---

## 7. Output schema for role agents

Do not impose a very tight 128–256 token cap. Use a soft instruction: “concise but complete.” Set max output high enough to avoid truncation.

Recommended generation limits:

- Role agents: `max_tokens = 768`.
- Aggregator: `max_tokens = 1024`.
- If outputs are regularly truncated, raise to 1,024 for roles and 1,536 for aggregator.

All role agents must return strict JSON.

```json
{
  "role": "fundamental_analyst",
  "task_category": "financial_numeric_qa",
  "final_answer": "...",
  "reasoning_summary": "Brief, concise explanation. Do not provide hidden chain-of-thought.",
  "evidence": ["short evidence phrase 1", "short evidence phrase 2"],
  "assumptions": ["short assumption if any"],
  "risk_flags": ["unit mismatch risk if any"],
  "self_confidence": 0.75
}
```

Rules:

- `final_answer` is mandatory.
- `self_confidence` must be a float in `[0, 1]`.
- `reasoning_summary` should be concise, not a long chain-of-thought.
- For classification tasks, `final_answer` must be one of:
  - `positive`
  - `negative`
  - `neutral`
- For numeric QA, `final_answer` should include number and unit if relevant.
- The role must use only the supplied benchmark context.
- The role must not browse, infer current market data, or introduce external facts.

---

## 8. Unified sample schema

All dataset adapters must produce this schema.

```python
class UnifiedSample(TypedDict):
    id: str
    dataset: str
    task_category: str
    context: str
    question: str
    gold_answer: str | float | int | None
    gold_evidence: list[str]
    answer_type: str  # "number", "text", "label", or "mixed"
    allowed_labels: list[str]
    metadata: dict
    split: str  # "calibration" or "test"
```

Example for FinQA:

```json
{
  "id": "finqa_train_000123",
  "dataset": "FinQA",
  "task_category": "financial_numeric_qa",
  "context": "... report text and table ...",
  "question": "What was the percentage change in revenue from 2019 to 2020?",
  "gold_answer": "12.5%",
  "gold_evidence": [],
  "answer_type": "number",
  "allowed_labels": [],
  "metadata": {"source_split": "train"},
  "split": "calibration"
}
```

Example for FPB:

```json
{
  "id": "fpb_000123",
  "dataset": "FinancialPhraseBank",
  "task_category": "sentiment_cls",
  "context": "",
  "question": "Classify the investor-perspective sentiment of the following financial sentence: ...",
  "gold_answer": "negative",
  "gold_evidence": [],
  "answer_type": "label",
  "allowed_labels": ["positive", "negative", "neutral"],
  "metadata": {},
  "split": "calibration"
}
```

---

## 9. Reliability table

### 9.1 Score collection

For every calibration sample `i`, category `c`, and selected role `a`:

1. Run role `a` independently.
2. Parse its JSON output.
3. Evaluate `final_answer` using the dataset-specific evaluator.
4. Store a score in `[0, 100]`.

Let:

```text
s[a, c, i] = score of role a on calibration sample i in category c
```

### 9.2 Mean score

```text
mu[a, c] = mean_i s[a, c, i]
```

### 9.3 Uncertainty

Use bootstrap 95% confidence interval half-width.

Procedure:

1. Given scores for one role/category, sample with replacement B times.
2. B should be 1,000 by default.
3. Compute the mean for each bootstrap sample.
4. Let lower = 2.5 percentile, upper = 97.5 percentile.
5. CI half-width:

```text
u[a, c] = (upper - lower) / 2
```

If fewer than 20 scores exist, use a conservative fallback:

```text
u[a, c] = max(10.0, standard_error * 1.96)
```

### 9.4 Effective reliability

```text
effective[a, c] = mu[a, c] - lambda * u[a, c]
```

Use:

```text
lambda = 1.0
```

Clamp:

```text
effective[a, c] = max(0, min(100, effective[a, c]))
```

### 9.5 Reliability table CSV format

Save:

```text
artifacts/reliability/reliability_table.csv
```

Columns:

```csv
role,task_category,mean_score,uncertainty,effective_score,n_samples
fundamental_analyst,financial_numeric_qa,78.20,4.10,74.10,500
numeric_checker,financial_numeric_qa,80.00,3.90,76.10,500
...
```

Also save a pivot version:

```text
artifacts/reliability/reliability_table_pivot.csv
```

---

## 10. Test-time methods

All methods must use the same role outputs for fairness.

For each test sample:

1. Select roles using `ROLE_SELECTION`.
2. Run each selected role independently, unless already cached.
3. Feed the role outputs to one of the four methods.
4. Produce final answer.
5. Evaluate final answer.

### 10.1 Method 1: single_best_role

For each category, select the role with the highest `effective_score` from the reliability table.

For the current sample:

```text
final_answer = output of best role for this category
```

For FinanceBench proxy category, use proxy reliability.

No LLM aggregator call is needed.

### 10.2 Method 2: unweighted_aggregator

Use an LLM aggregator for QA tasks. The aggregator sees all role outputs but no reliability table.

For classification tasks, use unweighted majority over role labels. Tie-break using average self-confidence, then deterministic role order.

QA task categories using LLM aggregator:

- `financial_numeric_qa`
- `table_text_qa`
- `open_book_filing_qa`

Classification task categories using code aggregation:

- `sentiment_cls`
- `aspect_sentiment_cls`

### 10.3 Method 3: self_confidence_weighted

Use each role’s own `self_confidence` as the weight.

For classification:

```text
score(label) = sum self_confidence(role) for roles predicting label
final_label = argmax_label score(label)
```

For QA:

Either:

1. Give the aggregator the role outputs and self-confidence values only; or
2. Select/weight higher-confidence outputs in the prompt.

Do not use historical reliability in this method.

### 10.4 Method 4: roundtable_lite

This is the proposed method.

For classification:

```text
weight(role, category) = effective_score(role, category)
score(label) = sum weight(role, category) for roles predicting label
final_label = argmax_label score(label)
```

For QA:

Use an LLM aggregator that receives:

1. The task.
2. The role outputs.
3. The task category.
4. A compact reliability ranking for the current category.

The aggregator must favor roles with high `effective_score`, not just majority opinion.

---

## 11. Dataset-specific evaluators

### 11.1 Shared normalization utilities

Implement:

```python
normalize_text(s: str) -> str
normalize_label(s: str) -> str
extract_numbers(s: str) -> list[float]
parse_percent_or_number(s: str) -> list[float]
```

Text normalization:

- lowercase
- strip whitespace
- remove punctuation except decimal points and minus signs where needed
- normalize commas in numbers
- normalize `%`, `percent`, `percentage`
- normalize `million`, `billion`, `thousand` if possible

### 11.2 Numeric match

A prediction is numerically correct if any predicted number matches any gold number under tolerance.

Default tolerances:

```python
ABS_TOL = 1e-3
REL_TOL = 1e-3
```

For percentages, normalize:

- `12.5%`, `12.5 percent`, and `0.125` may all refer to the same value depending on gold format.
- Implement both raw and percent-scaled comparisons.
- If gold contains `%`, compare prediction as percent.
- If prediction is decimal and gold is percent, also compare `prediction * 100`.

### 11.3 FinQA evaluator

Return score in `[0, 100]`.

Simplified first version:

```python
if numeric_match(pred.final_answer, gold_answer):
    score = 100
else:
    score = 0
```

Also log:

- extracted prediction numbers
- extracted gold numbers
- whether unit/scale mismatch was detected

### 11.4 TAT-QA evaluator

Preferred:

- Use the official TAT-QA evaluator if available and easy to integrate.

Fallback:

```python
if numeric_match(pred.final_answer, gold_answer):
    score = 100
elif normalized_exact_match(pred.final_answer, gold_answer):
    score = 100
else:
    score = token_f1(pred.final_answer, gold_answer) * 100
```

Save both exact/numeric and token-F1 components.

### 11.5 FPB evaluator

Allowed labels:

- positive
- negative
- neutral

Return:

```python
score = 100 if predicted_label == gold_label else 0
```

Aggregate metrics:

- accuracy
- macro F1
- per-class precision/recall/F1

### 11.6 FiQA-SA evaluator

First convert raw gold score to label:

```python
if score > 0.1: gold_label = "positive"
elif score < -0.1: gold_label = "negative"
else: gold_label = "neutral"
```

Then use the FPB evaluator.

### 11.7 FinanceBench evaluator

FinanceBench is auxiliary and more open-ended.

Implement a hybrid evaluator:

1. If the gold answer contains a number, use numeric match.
2. Compute token F1 between prediction and gold answer.
3. If evidence strings are available, compute evidence overlap:
   - exact substring match count
   - token overlap with evidence strings
4. Final score:

```text
if numeric_match:
    score = max(100, token_f1 * 100)  # effectively 100
else:
    score = 0.7 * token_f1 * 100 + 0.3 * evidence_overlap * 100
```

Also save raw qualitative outputs for manual review. Do not overclaim FinanceBench quantitative results.

---

## 12. Prompt templates

### 12.1 Shared system message for all roles

```text
You are a financial analysis role agent in an offline benchmark.
You must answer only from the provided context and question.
Do not use external market data, current prices, private knowledge, or browsing.
Do not give personalized investment advice.
Return strict JSON only.
Do not include markdown fences.
Use concise but complete reasoning_summary; do not provide hidden chain-of-thought.
```

### 12.2 Role-specific prompt additions

#### Fundamental Analyst

```text
Role: Fundamental Analyst.
Focus on financial statements, business fundamentals, accounting context, company performance, and financial ratios.
For numerical questions, identify the relevant values and compute carefully.
For filing questions, ground your answer in the provided context.
```

#### News/Evidence Analyst

```text
Role: News/Evidence Analyst.
Focus on extracting the most relevant evidence from the provided text.
Do not add facts not present in the context.
Your answer should make clear which evidence supports the final answer.
```

#### Sentiment Analyst

```text
Role: Sentiment Analyst.
Focus on investor-perspective financial sentiment.
For classification tasks, final_answer must be exactly one of: positive, negative, neutral.
Use the target/aspect if provided.
```

#### Numeric Checker

```text
Role: Numeric Checker.
Focus on arithmetic, units, scale, percentages, ratios, millions/billions, and consistency checks.
Be skeptical of unit mismatch.
For numerical QA, final_answer should be the most precise numeric answer you can infer from the context.
```

#### Risk Analyst

```text
Role: Risk Analyst.
Focus on uncertainty, missing assumptions, unsupported claims, ambiguity, and possible unit or evidence mismatch.
Still provide the best final answer, but flag risks clearly.
```

### 12.3 User prompt template for role agents

```text
Task category: {task_category}
Dataset: {dataset}
Allowed labels if any: {allowed_labels}

Context:
{context}

Question:
{question}

Return strict JSON with this schema:
{
  "role": "{role}",
  "task_category": "{task_category}",
  "final_answer": "...",
  "reasoning_summary": "...",
  "evidence": ["..."],
  "assumptions": ["..."],
  "risk_flags": ["..."],
  "self_confidence": 0.0
}

Requirements:
- final_answer is required.
- self_confidence must be a number from 0 to 1.
- For label tasks, final_answer must be exactly one of the allowed labels.
- For numeric tasks, include units if relevant.
- Use only the context above.
```

### 12.4 Roundtable-Lite aggregator system prompt

```text
You are the final aggregator in Finance ROUNDTABLE POLICY Lite.
You receive a financial QA task, role-agent outputs, and a reliability ranking for the current task category.
Use the reliability scores to decide which roles deserve more trust.
Do not follow majority opinion blindly.
Do not trust a high-confidence answer from a historically weak role over a historically reliable role without strong evidence.
Use only the provided context and role outputs.
Return strict JSON only.
Do not include markdown fences.
```

### 12.5 Roundtable-Lite aggregator user prompt

```text
Task category: {task_category}
Dataset: {dataset}

Context:
{context}

Question:
{question}

Reliability ranking for this task category:
{reliability_ranking}

Role outputs:
{role_outputs_json}

Return strict JSON:
{
  "method": "roundtable_lite",
  "final_answer": "...",
  "aggregation_summary": "Briefly explain which roles were trusted and why.",
  "used_roles": ["..."],
  "risk_flags": ["..."]
}

Requirements:
- For numeric QA, final_answer must include the final number and unit if relevant.
- For open-book QA, final_answer must be concise and evidence-grounded.
- Use reliability ranking as historical trust signal.
- Do not simply average all role answers.
```

### 12.6 Unweighted aggregator prompt

Same as Roundtable-Lite but remove reliability ranking and replace instruction with:

```text
No historical reliability information is available. Synthesize the best answer from all role outputs using only content quality and consistency.
```

### 12.7 Self-confidence weighted aggregator prompt

Same as Roundtable-Lite but replace reliability ranking with:

```text
Role self-confidence values:
{role_self_confidences}

Use these self-confidence values as the only weighting signal.
Do not use historical reliability.
```

---

## 13. Code structure

Create this repository structure.

```text
finance_roundtable_lite/
  README.md
  requirements.txt
  .env.example
  configs/
    experiment_standard.yaml
    prompts.yaml
  data_adapters/
    __init__.py
    base.py
    finqa_loader.py
    tatqa_loader.py
    fpb_loader.py
    fiqa_loader.py
    financebench_loader.py
  agents/
    __init__.py
    llm_client.py
    role_prompts.py
    role_runner.py
    json_utils.py
  evaluation/
    __init__.py
    normalize.py
    numeric_eval.py
    classification_eval.py
    text_eval.py
    financebench_eval.py
    metrics.py
  roundtable/
    __init__.py
    calibrate.py
    reliability.py
    aggregate.py
    methods.py
  experiments/
    run_prepare_data.py
    run_calibration.py
    run_test.py
    run_report.py
  artifacts/
    cache/
    samples/
    role_outputs/
    reliability/
    predictions/
    reports/
  tests/
    test_normalize.py
    test_numeric_eval.py
    test_classification_eval.py
    test_reliability.py
```

---

## 14. Configuration file

Create:

```text
configs/experiment_standard.yaml
```

Suggested content:

```yaml
seed: 42
model:
  provider: deepseek
  model_name: deepseek-v4-flash
  base_url_env: DEEPSEEK_BASE_URL
  api_key_env: DEEPSEEK_API_KEY
  temperature: 0.0
  top_p: 1.0
  role_max_tokens: 768
  aggregator_max_tokens: 1024
  timeout_seconds: 60
  max_retries: 3

reliability:
  bootstrap_samples: 1000
  confidence_level: 0.95
  lambda_uncertainty: 1.0

sampling:
  finqa:
    calibration_n: 500
    test_n: 500
  tatqa:
    calibration_n: 500
    test_n: 500
  fpb:
    calibration_n: 1000
    test_n: 1000
  fiqa:
    use_train_valid_for_calibration: true
    use_test_for_test: true
  financebench:
    heldout_n: 150

methods:
  - single_best_role
  - unweighted_aggregator
  - self_confidence_weighted
  - roundtable_lite

role_selection:
  financial_numeric_qa:
    - fundamental_analyst
    - news_evidence_analyst
    - numeric_checker
    - risk_analyst
  table_text_qa:
    - fundamental_analyst
    - news_evidence_analyst
    - numeric_checker
    - risk_analyst
  open_book_filing_qa:
    - fundamental_analyst
    - news_evidence_analyst
    - numeric_checker
    - risk_analyst
  sentiment_cls:
    - sentiment_analyst
    - news_evidence_analyst
    - risk_analyst
  aspect_sentiment_cls:
    - sentiment_analyst
    - news_evidence_analyst
    - risk_analyst
```

---

## 15. LLM client

Implement `agents/llm_client.py`.

Requirements:

- Use OpenAI-compatible Chat Completions client if DeepSeek endpoint supports it.
- Read API key from `.env`.
- Support retries with exponential backoff.
- Support request hashing and caching.
- Cache must include:
  - model name
  - temperature
  - system prompt
  - user prompt
  - max tokens
- Store raw response and parsed JSON separately.

Pseudo-interface:

```python
class LLMClient:
    def __init__(self, config: dict): ...

    def chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int,
        cache_key_extra: dict | None = None,
    ) -> dict:
        """Return parsed JSON. Retry/repair if needed."""
```

JSON repair procedure:

1. Try `json.loads` directly.
2. If markdown fences are present, strip them.
3. Extract first `{...}` JSON object if possible.
4. If still invalid, call the model once with a repair prompt.
5. If still invalid, store failure and return a fallback object with empty final_answer.

---

## 16. Data preparation script

Implement:

```text
experiments/run_prepare_data.py
```

Responsibilities:

1. Load datasets.
2. Convert to `UnifiedSample`.
3. Deterministically sample standard splits.
4. Save samples to JSONL.

Output files:

```text
artifacts/samples/calibration_finqa.jsonl
artifacts/samples/test_finqa.jsonl
artifacts/samples/calibration_tatqa.jsonl
artifacts/samples/test_tatqa.jsonl
artifacts/samples/calibration_fpb.jsonl
artifacts/samples/test_fpb.jsonl
artifacts/samples/calibration_fiqa.jsonl
artifacts/samples/test_fiqa.jsonl
artifacts/samples/test_financebench.jsonl
artifacts/samples/all_calibration.jsonl
artifacts/samples/all_test.jsonl
```

Important split policy:

- FinQA: calibration from train, test from dev/public gold split.
- TAT-QA: calibration from train, test from dev/public gold split.
- FPB: stratified random split with seed 42.
- FiQA-SA: train+validation calibration, test test.
- FinanceBench: held-out only.

---

## 17. Calibration script

Implement:

```text
experiments/run_calibration.py
```

Responsibilities:

1. Load all calibration samples.
2. For each sample, select roles.
3. Run each selected role.
4. Evaluate each role output.
5. Store role-level scores.
6. Build reliability table.

Output files:

```text
artifacts/role_outputs/calibration_role_outputs.jsonl
artifacts/reliability/calibration_scores.jsonl
artifacts/reliability/reliability_table.csv
artifacts/reliability/reliability_table_pivot.csv
artifacts/reliability/reliability_summary.json
```

Pseudo-code:

```python
for sample in calibration_samples:
    roles = select_roles(sample.task_category)
    for role in roles:
        output = run_role(role, sample)
        score_detail = evaluate_role_output(output, sample)
        write_jsonl("calibration_role_outputs", output)
        write_jsonl("calibration_scores", score_detail)

reliability_table = build_reliability_table(calibration_scores)
save_reliability_table(reliability_table)
```

---

## 18. Test script

Implement:

```text
experiments/run_test.py
```

Responsibilities:

1. Load test samples.
2. Load reliability table.
3. For each sample, run selected role agents.
4. Run each of the four methods.
5. Evaluate final answer from each method.
6. Save predictions and scores.

Output files:

```text
artifacts/role_outputs/test_role_outputs.jsonl
artifacts/predictions/test_predictions_single_best_role.jsonl
artifacts/predictions/test_predictions_unweighted_aggregator.jsonl
artifacts/predictions/test_predictions_self_confidence_weighted.jsonl
artifacts/predictions/test_predictions_roundtable_lite.jsonl
artifacts/reports/test_scores_by_method_dataset.csv
artifacts/reports/test_scores_by_method_category.csv
artifacts/reports/test_scores_detailed.jsonl
```

Pseudo-code:

```python
for sample in test_samples:
    roles = select_roles(sample.task_category)
    role_outputs = {role: run_role(role, sample) for role in roles}

    for method in METHODS:
        pred = run_method(method, sample, role_outputs, reliability_table)
        score = evaluate_final_prediction(pred, sample)
        save_prediction(method, sample, pred, score)
```

---

## 19. Reporting script

Implement:

```text
experiments/run_report.py
```

Responsibilities:

1. Read detailed test scores.
2. Produce summary tables.
3. Compute mean score by dataset and method.
4. Compute accuracy/F1 for classification datasets.
5. Compute numeric accuracy for FinQA/TAT-QA.
6. Compute FinanceBench auxiliary metrics.
7. Save a markdown report.

Output:

```text
artifacts/reports/final_report.md
artifacts/reports/final_report_tables.csv
```

Report sections:

1. Experiment setup.
2. Dataset sizes.
3. Role reliability table.
4. Main results by dataset.
5. Main results by task category.
6. Classification metrics.
7. FinanceBench qualitative examples.
8. Error analysis.
9. Cost summary.
10. Limitations.

---

## 20. Main result tables

The final report must include these tables.

### 20.1 Reliability table

```text
role × task_category: mean ± uncertainty, effective_score
```

### 20.2 Overall results

Rows: methods.

Columns:

- FinQA numeric accuracy
- TAT-QA score
- FPB accuracy
- FPB macro F1
- FiQA accuracy
- FiQA macro F1
- FinanceBench auxiliary score
- average score excluding FinanceBench
- average score including FinanceBench

### 20.3 Per-dataset results

Rows:

- dataset
- method
- metric values

### 20.4 Win/loss table

For each dataset, compare `roundtable_lite` vs each other method:

- mean difference
- bootstrap CI of difference
- win/tie/loss count

Do not overcomplicate statistical testing in first version. Bootstrap CI is sufficient.

---

## 21. Cost tracking

Implement a lightweight token and cost tracker.

For each LLM call, store:

- prompt tokens if available
- completion tokens if available
- total tokens
- cached or not
- estimated cost

If API response does not provide tokens, approximate with a tokenizer or character-based estimate:

```text
approx_tokens = ceil(len(text) / 4)
```

Save:

```text
artifacts/reports/cost_summary.csv
```

Columns:

```csv
phase,dataset,method,role,n_calls,input_tokens,output_tokens,estimated_cost_usd
```

---

## 22. Expected command sequence

The project should be runnable with these commands.

```bash
# 1. Create environment
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Configure API key
cp .env.example .env
# edit .env and add DEEPSEEK_API_KEY

# 3. Prepare datasets
python experiments/run_prepare_data.py --config configs/experiment_standard.yaml

# 4. Run calibration
python experiments/run_calibration.py --config configs/experiment_standard.yaml

# 5. Run test evaluation
python experiments/run_test.py --config configs/experiment_standard.yaml

# 6. Generate report
python experiments/run_report.py --config configs/experiment_standard.yaml
```

---

## 23. Requirements

Suggested `requirements.txt`:

```text
openai>=1.0.0
python-dotenv>=1.0.0
pydantic>=2.0.0
pandas>=2.0.0
numpy>=1.24.0
scikit-learn>=1.3.0
datasets>=2.18.0
tqdm>=4.66.0
tenacity>=8.2.0
pyyaml>=6.0.0
regex>=2023.0.0
```

Optional:

```text
pytest>=8.0.0
rich>=13.0.0
```

---

## 24. Unit tests

Implement these tests before running large experiments.

### 24.1 `test_numeric_eval.py`

Cases:

- `12.5%` matches `12.5 percent`.
- `0.125` matches `12.5%` when gold is percent.
- `1,200` matches `1200`.
- `1.2 million` matches `1200000` where scale conversion is enabled.
- Wrong numbers return false.

### 24.2 `test_classification_eval.py`

Cases:

- `Positive` normalizes to `positive`.
- invalid label returns no match.
- FiQA score conversion works for positive, negative, neutral.

### 24.3 `test_reliability.py`

Cases:

- mean score is correct.
- uncertainty is non-negative.
- effective score = mean - lambda * uncertainty.
- missing category fallback works.
- FinanceBench proxy category works.

### 24.4 `test_json_utils.py`

Cases:

- raw JSON parses.
- fenced JSON parses.
- JSON with extra text is extracted.
- malformed JSON returns fallback.

---

## 25. Acceptance criteria

The implementation is complete when all of the following are true:

1. `run_prepare_data.py` creates all required JSONL sample files.
2. `run_calibration.py` creates a non-empty reliability table.
3. Reliability table has rows for all roles/categories with calibration data.
4. `run_test.py` generates predictions for all four methods.
5. Classification tasks do not require LLM aggregation.
6. QA tasks can run LLM aggregation for unweighted, self-confidence, and roundtable-lite methods.
7. No test sample updates the reliability table.
8. The final report includes main result tables and cost summary.
9. All LLM calls are cached.
10. Re-running the same command does not duplicate API calls unless cache is disabled.
11. Unit tests pass.

---

## 26. Important implementation warnings

### 26.1 Do not leak test data

Never update reliability scores using test results.

### 26.2 Do not browse or use external finance data

All role agents must answer only from benchmark context.

### 26.3 Do not overclaim FinanceBench

FinanceBench open-source sample is small and open-ended. Treat it as auxiliary held-out evaluation and qualitative analysis.

### 26.4 Do not use hidden chain-of-thought

Prompts should ask for concise `reasoning_summary`, not full chain-of-thought.

### 26.5 Do not impose overly tight output caps

Use soft brevity instruction and sufficiently high `max_tokens`. Truncation would damage answer quality and evaluation.

### 26.6 Keep same base model across roles

Use the same model for all roles in version 1. This isolates role reliability rather than mixing role differences with model differences.

### 26.7 Keep temperature at 0

Use `temperature = 0.0` to reduce variance and cost from retries.

---

## 27. Minimal README content

The README should explain:

1. What Finance ROUNDTABLE POLICY Lite is.
2. That it is an offline benchmark experiment, not investment advice.
3. That TradingAgents is used only as a role design inspiration / role pool, not as a trading system.
4. Which datasets are used.
5. How to run the pipeline.
6. Where artifacts are saved.
7. How to reproduce results.

---

## 28. Suggested final report wording

Use cautious wording:

```text
Finance ROUNDTABLE POLICY Lite evaluates whether historical role-level reliability improves offline financial QA aggregation. The system estimates each role’s reliability from public benchmark calibration splits and freezes the reliability table before test-time inference. Results compare Roundtable-Lite against single-best-role, unweighted aggregation, and self-confidence weighting.
```

Avoid claims like:

```text
This system improves real trading performance.
This system provides investment advice.
This system is production-ready.
```

---

## 29. Optional extensions for later, not version 1

Do not implement these initially:

1. More roles.
2. More models.
3. Full FinBen.
4. Full TradingAgents debate graph.
5. FinanceBench LLM judge.
6. Human expert review.
7. Live SEC filing retrieval.
8. Trading/backtest tasks.
9. Role selection learned dynamically.
10. Model × role × task reliability tensor.

---

## 30. Final deliverables

Codex should produce:

```text
1. A runnable Python repository.
2. Dataset adapters for the five datasets.
3. Role-agent wrappers for five roles.
4. DeepSeek/OpenAI-compatible LLM client.
5. Automatic evaluators.
6. Calibration pipeline.
7. Reliability table builder.
8. Four method implementations.
9. Test pipeline.
10. Report generator.
11. Unit tests.
12. README.
```

The final output should allow the user to run the full Standard experiment with one config file and inspect all intermediate artifacts.
