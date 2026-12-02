# Knowledge-Guided Web Agent

An experimental framework for element grounding in LLM-based web agents using structured action knowledge, heuristic HTML ranking, and LLM-assisted candidate selection.

**Status:** Academic research prototype — offline evaluation only. The experiments reveal substantial limitations; this is not a production-ready browser agent.


## Overview

Web agents must identify the correct page element before they can execute an action. This project investigates whether hand-written HTML rules and task-aware ranking can reduce the candidate pool while preserving the target element.

## Architecture

```mermaid
flowchart TD
    A[Task, domain and HTML snapshot] --> B[KB1: action-type lookup]
    B --> C[KB2: heuristic DOM ranking]
    A --> C
    C --> D[Top-10 candidates]
    D --> E[Top-5 candidates for LLM]
    E --> F[Selected backend node ID]
    D --> G[Offline ranking evaluation]
    F --> G
```

- **KB1:** domain/subdomain lookup with keyword fallback for predicting an action type. The builder retains the first observed action sequence for each domain/subdomain.
- **KB2:** JSON rules and heuristic scoring based on HTML attributes, task keywords, parent context, associated labels, and element position.
- **LLM selector:** Llama 3.1 8B Instant through Groq, selecting an index from up to five candidates.
- **Evaluation:** compares selected node IDs with annotated targets in Mind2Web. No browser actions are executed.

## Historical experimental results

The following metrics were recalculated from the included `results/results.csv`. They describe the original experiment, not a newly reproduced run. The first 100 training records were attempted; 97 were retained. The exact historical code revision and input CSV have not been independently verified.

| Metric | Result |
|---|---:|
| Broad HTML candidate coverage | 86.6% |
| KB2 Top-1 | 7.2% |
| KB2 Top-3 | 20.6% |
| KB2 Top-5 | 24.7% |
| KB2 Top-10 | 34.0% |
| Truncated MRR@10 | 0.160 |
| KB2 + LLM selection accuracy | 7.2% |
| Keyword-matchable subset Top-10 (33 records) | 69.7% |
| Non-matchable subset Top-10 (64 records) | 15.6% |
| Mean broad HTML element count | 811.9 |
| Nominal reduction to 10 candidates | 98.8% |

The coverage figure is not an element-selection baseline. The broad HTML count includes generic div/span elements and uses a different tag set from the KB2 filter. The nominal reduction does not establish runtime, token-cost or accuracy improvement.

The recorded random-shortlist accuracy is 12.4%, but the evaluation resets the seed per record, repeatedly selecting the same shortlist position. It is not a reliable uniform-random baseline. The expected accuracy under uniform sampling from the saved ten-element lists is 3.4%.

## Findings

The target element appears in the top ten much more frequently when task keywords overlap with its text or selected attributes. This retrospective subset is defined using ground-truth information and is not a deployment-time routing strategy. The LLM did not improve aggregate Top-1 accuracy in the recorded experiment.

## Repository structure

```text
agent/       # KB2 ranking and Groq selector
kb/          # JSON knowledge bases
scripts/     # Dataset checks, build scripts and diagnostics
eval/        # Offline evaluation
results/     # Historical experimental output
data/        # Dataset setup instructions
```

## Setup

Run all commands from the repository root. Python 3.10+ is suggested; exact historical dependency versions are not recorded.

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
```

Linux/macOS:

```bash
source .venv/bin/activate
cp .env.example .env
```

```bash
pip install -r requirements.txt
```

Set `GROQ_API_KEY` in `.env` using a key from https://console.groq.com/. The API model identifier in the original code is `llama-3.1-8b-instant`; availability and quotas may change.

Obtain Mind2Web from https://github.com/OSU-NLP-Group/Mind2Web and prepare `data/train.csv` as described in [data/README.md](data/README.md). The original CSV conversion procedure is not included.

## Usage

```bash
python scripts/step1_verify.py
python scripts/step2_build_kb1.py
python scripts/step3_test_kb2.py
python scripts/test_groq.py
python eval/run_eval.py
```

The builder overwrites `kb/kb1.json`, and evaluation overwrites `results/results.csv`. Preserve the historical outputs before running again. The separate `step5_agent.py` demonstration uses annotated action representations and is not equivalent to the KB1-based evaluator. Diagnostic scripts are exploratory.

## Known limitations

- Small, consecutive training-set sample; no held-out evaluation or established generalization.
- Potential overlap between KB1 construction and evaluation data.
- Predicted action imbalance: 89 CLICK, six SELECT and two TYPE. The cause has not been verified against the original data.
- Fragile parsing of serialized annotations and incomplete support for knowledge-base rule fields.
- No live browser execution, multi-step task success measurement, or GUI benchmark.
- No controlled LLM-only baseline, ablation study, or verified latency/cost comparison.
- API failures may be counted as wrong selections without separate logging.
- Historical implementation has known ranking and parsing issues; results should be reevaluated after fixes.

## Future work

- Robust structured dataset parsing and consistent KB1 normalization.
- Semantic embedding-based candidate ranking and improved action prediction.
- Held-out evaluation, controlled baselines, ablations and API error reporting.
- Unit tests for ranking and parsing; live browser experiments with appropriate safeguards.

## References

- [Mind2Web](https://github.com/OSU-NLP-Group/Mind2Web) — dataset and benchmark.
- ReAct: Synergizing Reasoning and Acting in Language Models.
- KnowAgent: Knowledge-Augmented Planning for LLM-Based Agents.
