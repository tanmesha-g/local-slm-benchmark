"""Home page of the dashboard. Start it with:  streamlit run app.py"""
import streamlit as st

from slmbench.config import BENCHMARK_OPTIONS, MODELS
from slmbench.dashboard_style import MODEL_COLOURS
from slmbench.queries import benchmark_runs, read_table

st.set_page_config(page_title="Local SLM benchmark", layout="wide")

st.title(":material/leaderboard: Local SLM benchmark")
st.write("Three small language models, run locally with Ollama on one laptop (CPU only), "
         "tested on the same questions under the same settings. Nothing is sent to the cloud.")

# ---------------- The models ----------------
st.subheader(":material/smart_toy: The models")
columns = st.columns(len(MODELS))
for column, model in zip(columns, MODELS):
    with column.container(border=True):
        st.markdown(f'<div style="height:4px;background:{MODEL_COLOURS[model["label"]]};'
                    'border-radius:2px"></div>', unsafe_allow_html=True)
        st.markdown(f"**{model['label']}**")
        st.code(model["name"], language=None)

# ---------------- What is stored ----------------
st.subheader(":material/database: What is stored")
try:
    runs = benchmark_runs()
    counts = read_table("SELECT run_type, COUNT(*) AS runs FROM runs GROUP BY run_type")
    answers = read_table("SELECT COUNT(*) AS n FROM results")["n"].iloc[0]
    count = dict(zip(counts["run_type"], counts["runs"]))
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Benchmark runs", len(runs))
    c2.metric("Playground answers", count.get("playground", 0))
    c3.metric("Temperature experiments", count.get("temperature", 0))
    c4.metric("Answers in the database", f"{answers:,}")
    if not runs.empty:
        st.caption(f"Latest complete benchmark run started {runs['started'].iloc[0][:16].replace('T', ' ')} "
                   f"(dataset {runs['dataset_version'].iloc[0]}).")
except Exception:
    st.info("No database yet. Run a benchmark first:  python benchmark_run.py")

# ---------------- The pages ----------------
st.subheader(":material/menu_book: The pages")
st.markdown("""
| Page | What it shows |
|---|---|
| **System monitor** | CPU, RAM and which model is loaded right now |
| **Benchmark results** | One stored run: scores by category (general / fintech / knowledge kept apart), consistency across rounds, speed race, human summary scores, every answer side by side |
| **Performance analytics** | The same run as charts: latency, speed per round and per task type, loading time, memory over time, JSON validity, CPU |
| **Playground** | Ask one model anything with your own temperature and length limit |
| **Compare models** | One question to several models, one after another, answers side by side |
| **Temperature experiment** | The same question at several temperatures, repeated, to measure variation and quality |
""")

# ---------------- How to read the results ----------------
st.subheader(":material/fact_check: How to read the results")
st.markdown(f"""
- **Benchmark settings are fixed:** temperature {BENCHMARK_OPTIONS['temperature']}, seed {BENCHMARK_OPTIONS['seed']},
  context {BENCHMARK_OPTIONS['num_ctx']} tokens, answers limited to {BENCHMARK_OPTIONS['num_predict']} tokens;
  6-minute pre-heat, 3 rounds with the model order rotated, one model in memory at a time.
- **Every number comes from one run.** Runs are never averaged or mixed; the page always names the run.
- **Automatic and human scores are kept apart.** Code marks the 29 tests with one correct answer;
  the 6 summaries are scored by a person with a written rubric. No AI model judges the answers.
- **Small sample:** 3 tests per task type. A difference of 2 tests or fewer is reported as "no clear difference".
- **Speed depends on the task:** one model can be much faster on structured output (JSON) than on ordinary text.
- **One laptop:** speeds and memory are for this machine (Intel i5-1235U, 16 GB RAM, no GPU) and will differ elsewhere.
""")

st.caption("Start a full benchmark in the terminal with  python benchmark_run.py  (about 36 minutes); "
           "the results appear here within a minute of it finishing.")

