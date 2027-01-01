"""Performance analytics: the measurements of one stored run, as charts."""
import json

import pandas as pd
import plotly.express as px
import streamlit as st

from slmbench.dashboard_common import choose_run, load_results
from slmbench.dashboard_style import MODEL_COLOURS

st.set_page_config(page_title="Performance analytics", layout="wide")
st.title(":material/monitoring: Performance analytics")

run_id = choose_run()
results = load_results(run_id)
models = list(MODEL_COLOURS)


def show(fig, key, height=320, y_title=None):
    """Draw a Plotly chart in the dashboard's common style."""
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=10, b=0), legend_title=None,
                      xaxis_title=None, yaxis_title=y_title)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, key=key)


def grouped_bar(rows, x, y, y_title, key, text_format=".1f"):
    """Bars grouped by x, one bar per model in the model's colour."""
    fig = px.bar(rows, x=x, y=y, color="model", barmode="group", text_auto=text_format,
                 color_discrete_map=MODEL_COLOURS, category_orders={"model": models})
    show(fig, key, y_title=y_title)


# ---------------- 1. Latency ----------------
st.subheader(":material/timer: Response latency")
rows = []
for m in models:
    r = results[results["model_label"] == m]
    rows.append({"model": m, "measure": "Time to first word", "seconds": r["ttft_s"].median()})
    rows.append({"model": m, "measure": "Time for the whole answer", "seconds": r["wall_s"].median()})
grouped_bar(pd.DataFrame(rows), "measure", "seconds", "seconds (median)", "latency", ".2f")
st.caption("Median over all answers of the run (3 rounds × 35 tests per model). Time to first word "
           "includes reading the question; the whole answer also depends on how long the answer is.")

# ---------------- 2. Writing speed per round ----------------
st.subheader(":material/speed: Writing speed in each round")
rows = []
for m in models:
    for rnd in sorted(results["round"].unique()):
        r = results[(results["model_label"] == m) & (results["round"] == rnd)]
        rows.append({"model": m, "round": f"Round {rnd}",
                     "tokens per second": r["output_tokens"].sum() / r["eval_s"].sum()})
grouped_bar(pd.DataFrame(rows), "round", "tokens per second", "tokens per second", "speed")
st.caption("All generated tokens ÷ all generation time in that round. Bars of similar height = "
           "stable speed; the Benchmark results page shows the median of these rounds.")

# ---------------- 2b. Writing speed by task type ----------------
st.subheader(":material/category: Writing speed by task type")
speed = (results.groupby(["task_type", "model_label"])[["output_tokens", "eval_s"]].sum().reset_index())
speed["tokens per second"] = speed["output_tokens"] / speed["eval_s"]
speed["task_type"] = speed["task_type"].str.replace("_", " ")
speed = speed.rename(columns={"model_label": "model"}).sort_values("task_type")
grouped_bar(speed, "task_type", "tokens per second", "tokens per second", "speed_by_task")
st.caption("All rounds; tokens ÷ generation time for each kind of task. One overall speed can hide "
           "differences: a model may write much faster on predictable output such as JSON than on "
           "ordinary text, so the overall number depends on the mix of tasks in the benchmark. "
           "Very short answers (one-word labels) give less reliable speeds.")

# ---------------- 3. Model loading time ----------------
st.subheader(":material/hourglass: Model loading time")
loads = (results.groupby(["model_label", "round"])["block_load_s"].first()     # one load per model per round
         .reset_index().rename(columns={"model_label": "model", "block_load_s": "seconds"}))
loads["round"] = "Round " + loads["round"].astype(str)
grouped_bar(loads, "round", "seconds", "seconds", "load")
st.caption("Each model is loaded once per round, before its first test (the warm-up). Loading is "
           "measured separately and never counted in the writing speed.")

# ---------------- 4. Memory over the answers ----------------
st.subheader(":material/memory: Model memory during round 1")
round1 = results[results["round"] == 1].sort_values("result_id").copy()
round1["answer number"] = round1.groupby("model_label").cumcount() + 1          # 1, 2, ... 35 per model
round1["model"] = round1["model_label"]
fig = px.line(round1, x="answer number", y="peak_runner_ram_mb", color="model",
              color_discrete_map=MODEL_COLOURS, category_orders={"model": models})
show(fig, "ram", y_title="MB (llama-server)")
first_last = round1.groupby("model")["peak_runner_ram_mb"].agg(["first", "last"]).reindex(models)
columns = st.columns(len(models))
for column, m in zip(columns, models):
    first, last = first_last.loc[m, "first"], first_last.loc[m, "last"]
    column.metric(m, f"{last:,.0f} MB", f"{last - first:+,.0f} MB since the first answer",
                  delta_color="off")
st.caption("RAM of the model's llama-server process, measured during each answer. A rising line means "
           "memory grows with every request, so one 'peak RAM' number would depend on how many questions "
           "were asked. The cause of a rise is not measured here.")

# ---------------- 5. Accuracy by task type ----------------
st.subheader(":material/fact_check: Accuracy by task type (round 1, automatic scores)")
scored = results[(results["round"] == 1) & results["passed"].notna()]
for category, name in [("general", "A General"), ("fintech", "B Fintech")]:
    rows = (scored[scored["category"] == category]
            .groupby(["task_type", "model_label"])["passed"].sum().reset_index()
            .rename(columns={"model_label": "model", "passed": "tests passed"}))
    rows["task_type"] = rows["task_type"].str.replace("_", " ")
    st.caption(f"{name} – 3 tests per task type")
    grouped_bar(rows, "task_type", "tests passed", "tests passed (of 3)", f"acc_{category}", "d")

# ---------------- 6. JSON validity ----------------
st.subheader(":material/data_object: JSON answers (round 1)")
json_rows = scored[scored["score_details_json"].str.contains("strict_json_valid", na=False)]
rows = []
for m in models:
    details = [json.loads(d) for d in json_rows.loc[json_rows["model_label"] == m, "score_details_json"]]
    total = len(details)
    rows.append({"model": m, "measure": "Valid JSON as written",
                 "answers": sum(d["strict_json_valid"] for d in details)})
    rows.append({"model": m, "measure": "Valid after removing a code fence",
                 "answers": sum(d["lenient_json_valid"] for d in details)})
    rows.append({"model": m, "measure": "Every field correct",
                 "answers": sum(d["fields_correct"] == d["fields_total"] for d in details)})
grouped_bar(pd.DataFrame(rows), "measure", "answers", f"answers (of {total})", "json", "d")
st.caption("The three-part JSON rule: valid as written, valid after removing only a surrounding ``` "
           "fence, and field accuracy. Kept apart so formatting and extraction are not mixed.")

# ---------------- 7. CPU ----------------
st.subheader(":material/developer_board: CPU use while answering")
columns = st.columns(len(models))
for column, m in zip(columns, models):
    cpu = results.loc[results["model_label"] == m, "runner_cpu_pct"].median()
    column.metric(m, f"{cpu:.0f} %")
st.caption("Median CPU use of the model process, as a share of all 12 logical processors. "
           "GPU use is not measured (CPU-only inference).")
