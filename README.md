# Local SLM Benchmark

**Which AI model fits *your* task? A leaderboard can't tell you.**

Public leaderboards rank models on general tests, usually on powerful GPUs. They don't tell you which model handles *your* task well, on *your* hardware. So I built a local app that tests three small language models (SLMs) on my own 35 tasks, general and fintech, on a 16 GB laptop with no GPU. It measures answer quality, speed and memory, and an interactive dashboard shows every result, with the limits of each number stated next to it.

![Benchmark results page](docs/screenshots/benchmark-results.png)
*Automatic scores by category, with verdicts based on a rule fixed before the run.*

---

## At a glance

- **3 models** from three different developers, the same size class and the same settings: Llama 3.2 3B (Meta), Qwen 3.5 4B (Alibaba) and Gemma 4 E2B (Google)
- **35 fixed test cases** in three groups: general tasks, fintech tasks with the domain facts given in the prompt, and a small knowledge-recall group
- **315 measured answers**: 35 tests × 3 models × 3 rounds, run in rotated order
- **Scoring:** automatic Python checks where an answer can be checked; a transparent human rubric for summaries
- **Runs 100% locally:** Ollama for the models, SQLite for the results, Streamlit for the dashboard. No cloud APIs, no paid tools

## Key results

From one benchmark run on 20 Dec 2026 (Intel i5-1235U, 16 GB RAM, CPU only):

| | Llama 3.2 3B | Qwen 3.5 4B | Gemma 4 E2B |
|---|---|---|---|
| General tasks, auto-scored (of 15) | 13 | 15 | 14 |
| Fintech tasks, auto-scored (of 9) | 6 | 9 | 9 |
| Summaries, human rubric: general / fintech (of 24 each) | 19 / 19 | 22 / 22 | 21 / 19 |
| Generation speed (tokens per second, median of 3 rounds) | 13.0 | 9.7 | 21.4 |
| Typical time per answer (median) | 5.9 s | 8.3 s | 3.0 s |
| Memory: at first request → after 35 requests | 2.5 → 3.1 GB | 3.6 → 7.1 GB | 4.7 → 4.8 GB |

**What this means:**
- **Quality:** Qwen and Gemma handled the fintech tasks reliably. Llama fell behind there, with extraction and date errors. On general tasks, the three were within 2 tests of each other. I decided in advance to call that "no clear difference".
- **Speed:** Gemma was fastest overall, but mostly on structured (JSON) output. On free text, it was roughly level with Llama.
- **Memory:** Qwen's memory grew with every request, until the model was reloaded. On a 16 GB laptop, that matters for long sessions.
- **Repeatability:** at temperature 0, all 105 answers per model were word-for-word identical across the 3 rounds.
- **Recall:** all three were weak at recalling facts they weren't given (1–2 of 5). This is why the fintech tests supply the facts in the prompt.

**So, for this laptop and these tasks:** Gemma 4 E2B offered the best balance of quality and speed. Qwen 3.5 4B had the most complete answers, but it was the slowest, and its memory grew. These are results from one small benchmark on one machine, not a general ranking (see [Limitations](#limitations)).

---

## Problem, approach and trade-offs

### The problem
When a team builds with AI, one early decision is which model to use. The usual shortcut is a public leaderboard. But a model that ranks high on general tests can still fail on your task: it can invent an amount when extracting a payment, or pick a payment date that breaks the rules it was given (both happened in this benchmark). And the leaderboard says nothing about speed or memory on the machine you'll actually use.

So the reliable way to choose is to **test the candidate models on your own tasks, under your own constraints**. This project does that for one realistic constraint: running **locally**, with no cloud. That's the situation for teams such as:
- **a bank or payments team**, whose payment messages contain customer names, accounts and amounts that have to stay inside the company
- **a healthcare or legal team**, working with patient records or confidential documents
- **a team building an offline feature**, such as an app for field staff with no reliable internet
- **a team with high volumes of simple tasks**, like sorting or extracting from thousands of documents, where per-request cloud costs add up

### Who it's for
Anyone choosing a model for a specific use case: a product manager scoping an AI feature, or an engineer comparing models before building. Fintech is the example domain, because financial data is a typical case where data can't leave the company, and because the tasks (extracting, classifying and converting payments) have clear right answers to check against.

### What I set out to prove
That a fair model decision needs **three kinds of evidence side by side**: quality on your own tasks, speed, and resource cost. And that each of these can be measured honestly on a normal laptop.

### Key decisions and trade-offs
| Decision | Why | Trade-off |
|---|---|---|
| Three models of **similar size**, from **different developers** | Compares design approaches at the same hardware cost, rather than "bigger is better" | Doesn't show how quality grows with size |
| **Same settings** for all: 4-bit quantisation (Q4_K_M), temperature 0, fixed seed, same context and answer length | Differences come from the models, not the settings | Temperature 0 isn't how every product would run a model, so I tested temperature separately |
| **Facts supplied in the prompt** for fintech tests | Tests whether a model can *use* information, which is what a product relies on, not what it memorised | Recall is reported separately, as its own small group |
| **Automatic checks** where possible; a **human rubric** for summaries | Repeatable, transparent scoring. No AI model judges another as if it were ground truth | Human scoring is slower, and depends on one scorer |
| **"No clear difference" rule set before the run** (≤ 2 tests) | Stops me reading meaning into noise after seeing the results | Small real differences may be hidden |
| **3 rounds in rotated order**, one model in memory at a time, median speed | Controls for warm-up, order effects and background activity | A full run takes about 36 minutes |
| **Report memory at two points**, not one "peak" | Qwen's memory grows per request, so one number would mislead | Slightly more complex to read |
| **Local only** (Ollama, SQLite, Streamlit) | Free, private, reproducible on any laptop | No GPU results |

### What I learned
- **Define "better" before you measure.** The ranking changes with the criterion: Qwen for completeness, Gemma for speed, Llama for the lowest memory.
- **Averages hide things.** Gemma's speed advantage came mostly from one task type, and Qwen's memory growth only appeared over many requests.
- **Honest limits are part of the result.** Every chart in the dashboard says what it can and can't show.

### What I'd do next
- Repeat on a second machine, and add more tests per task type, to check how stable the ranking is
- Investigate the two unverified explanations: Gemma's speculative decoding, and Qwen's memory growth
- Add a second human scorer, to measure scorer agreement
- Add a cost-per-answer view (time × energy), for local vs cloud decisions

---

## The dashboard

A home page and six pages, all reading real stored results:

| Page | What it shows |
|---|---|
| **Home** | The three models, what's stored, and how to read the results |
| **System monitor** | Live CPU and RAM, and which model is loaded |
| **Benchmark results** | Scores by category, consistency across rounds, speed, the human summary scores, and the three answers to any test side by side |
| **Performance analytics** | Latency, speed per round and per task type, load time, memory over time, accuracy by task type, JSON checks, CPU |
| **Playground** | Ask one model anything, with adjustable temperature and answer length |
| **Compare models** | The same question to several models, with their answers and timings side by side |
| **Temperature experiment** | The same question at several temperatures and repeats, to see how much answers vary |

![Performance analytics page](docs/screenshots/performance-analytics.png)
*Generation speed in each of the 3 rounds: stable for Llama and Qwen. Gemma was about 10% slower in round 3, probably because of background activity on the laptop.*

![Temperature experiment page](docs/screenshots/temperature-experiment.png)
*Temperature experiment on one benchmark task (FIN-JSON-01, payment to JSON), 3 repeats at each temperature: answers barely varied even at 0.9, and quality didn't change.*

---

## Limitations

- **Small dataset:** 35 tests, about 3 per task type. Enough to show patterns, not to rank models in general.
- **One laptop, one run**, CPU only. Results on other hardware will differ.
- **Summary scores:** drafted with an AI assistant, then checked and finalised by me (I changed 3 of 18). One scorer, not blind to the AI's suggestions. Differences of a few points out of 24 are indicative only.
- **Temperature experiments:** one question each, 3 repeats per setting. An illustration, not a general result.
- **Two explanations are unverified:** Gemma's speed pattern is *probably* its speculative decoding, and the cause of Qwen's memory growth is unknown.
- **Tokens differ between models** (each has its own tokeniser), so I also report characters per second. It gives the same ranking.

---

<details>
<summary><b>Methodology in detail</b></summary>

### Models
| Model | Developer | Ollama tag | Notes |
|---|---|---|---|
| Llama 3.2 3B Instruct | Meta | `llama3.2:3b-instruct-q4_K_M` | Classic dense transformer (2024), the baseline |
| Qwen 3.5 4B | Alibaba | `qwen3.5:4b-q4_K_M` | Hybrid architecture. Thinking mode switched off |
| Gemma 4 E2B | Google | `gemma4:e2b-it-q4_K_M` | Edge-optimised, ~2B effective parameters, ships with a speculative-decoding draft model. Thinking mode switched off |

Excluded: `qwen3.5:2b` (its default quantisation differs), `gemma4:e4b` (too heavy for 16 GB), and models under ~1B (too weak to show differences).

### Dataset (`data/benchmark_tests.json`, version 0.5)
- **General (18):** summarisation, information extraction, classification, instruction following, reasoning from given facts, JSON generation (3 each)
- **Fintech (12):** payment extraction, payment summary, payment classification using supplied definitions, payment-to-JSON (3 each)
- **Knowledge (5):** recall without supplied facts, reported separately
- Each test has an ID, a category, a task type, the prompt and the expected output. 29 tests are scored automatically, and the 6 summaries by the human rubric.

### Scoring
- **Automatic (Python):** exact labels for classification, field-by-field comparison for extraction, required-format checks for instruction following, and a three-part check for JSON (valid JSON, the right fields, the right values)
- **Human rubric for summaries (out of 8):** key points covered, completeness, correctness, relevance, conciseness
- Automatic results and human scores are **stored and shown separately**, and never combined into one overall score. General and fintech scores are also kept separate.

### Protocol
- 6-minute pre-heat, so the laptop is at a steady temperature
- 3 rounds, rotated order (L-Q-G, Q-G-L, G-L-Q), one model in memory at a time
- Settings for every request: temperature 0, seed 42, context 4,096 tokens, maximum 200 output tokens
- Quality from round 1. Consistency from all 3 rounds. Speed as the median of the rounds, each computed as total output tokens ÷ total generation time
- Model load time is measured separately from answer time

### Metrics (from Ollama's response data, plus psutil)
Total time, load time, time to first token, input and output tokens, tokens per second, the model process's memory, and CPU use. GPU use isn't measured: the models ran on the CPU.

</details>

<details>
<summary><b>Architecture</b></summary>

```mermaid
flowchart LR
    D[data/benchmark_tests.json] --> B[benchmark_run.py]
    B <-->|prompts and answers| O[Ollama<br/>local models]
    B --> S[slmbench/scoring.py]
    B --> DB[(results/benchmark.db<br/>SQLite)]
    DB --> Q[slmbench/queries.py]
    Q --> UI[Streamlit dashboard<br/>Home.py + pages/]
    UI <-->|live questions| O
```

| Part | Role |
|---|---|
| `slmbench/config.py` | Models and the fixed benchmark settings |
| `slmbench/ollama_runner.py` | Loads a model, sends a prompt and collects Ollama's timing data |
| `slmbench/system_monitor.py` | CPU and memory measurement (psutil) |
| `slmbench/dataset.py`, `scoring.py` | Loads the tests; the automatic scoring rules |
| `slmbench/storage.py`, `queries.py` | Writing to and reading from the SQLite database |
| `slmbench/live_runs.py` | Runs from the dashboard, with a lock so only one model job runs at a time |
| `benchmark_run.py` | The full benchmark (terminal command) |
| `Home.py`, `pages/` | The dashboard |
| `experiments/` | The small learning scripts I wrote first |

</details>

<details>
<summary><b>Run it yourself</b></summary>

**You need:** Windows, macOS or Linux; about 16 GB RAM; Python 3.12; and [Ollama](https://ollama.com/download).

```
ollama pull llama3.2:3b-instruct-q4_K_M
ollama pull qwen3.5:4b-q4_K_M
ollama pull gemma4:e2b-it-q4_K_M

git clone https://github.com/tanmesha-g/local-slm-benchmark.git
cd local-slm-benchmark
python -m venv .venv
.venv\Scripts\Activate.ps1        # on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

streamlit run Home.py
```

The repository includes my results database, so the dashboard shows my benchmark straight away.

**To run the benchmark yourself:** set `QUICK_MODE = False` at the top of `benchmark_run.py`, close other heavy apps, then run `python benchmark_run.py` (about 36 minutes on my laptop). **Don't use the live dashboard pages while it runs**, since both would load models at the same time.

**Tested with:** Python 3.12.10, Ollama 0.40.21, ollama 0.6.5, streamlit 1.69.0, pandas 3.1.2, plotly 7.3.0, psutil 7.2.2.

</details>