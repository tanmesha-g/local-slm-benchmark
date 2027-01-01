"""Temperature experiment: the same question at several temperatures, repeated, to see how answers change."""
import json

import pandas as pd
import plotly.express as px
import streamlit as st

from slmbench.config import MODELS
from slmbench.dashboard_common import load_tests
from slmbench.dashboard_style import MODEL_COLOURS
from slmbench.dataset import build_prompt
from slmbench.live_runs import BusyError, finish, job_status, run_and_save, start_background_job, start_run
from slmbench.queries import run_results, temperature_runs

st.set_page_config(page_title="Temperature experiment", layout="wide")
st.title(":material/device_thermostat: Temperature experiment")
st.caption("Only the temperature changes: same question, same models, same length limit. Each answer is "
           "repeated, with no fixed seed, so the variation between repeats can be measured.")

SECONDS_PER_ANSWER = 10          # rough guess for the time estimate only

# ======================= Run a new experiment =======================
with st.expander("Run a new experiment", expanded=True, icon=":material/science:"):
    labels = [m["label"] for m in MODELS]
    chosen = st.multiselect("Models", labels, default=labels)
    temperatures = sorted(st.multiselect("Temperatures", [0.0, 0.1, 0.3, 0.5, 0.7, 0.9, 1.2, 1.5],
                                         default=[0.1, 0.5, 0.9]))
    repeats = st.slider("Repeats at each temperature", 2, 5, 3)

    source = st.radio("Question", ["A benchmark test (answers are scored)", "My own question"], horizontal=True)
    tests = load_tests()
    test = None
    if source.startswith("A benchmark"):
        scored_tests = [t for t, v in tests.items() if v["scoring_method"] != "human_rubric"]
        test_id = st.selectbox("Benchmark test", scored_tests, index=scored_tests.index("FIN-JSON-01"),
                               format_func=lambda t: f"{t} · {tests[t]['task_type'].replace('_', ' ')}")
        test = tests[test_id]
        prompt = build_prompt(test)
        max_tokens = 200                                   # same limit as the benchmark
        st.text(prompt)
    else:
        prompt = st.text_area("Your question", height=100)
        max_tokens = st.slider("Answer length limit (tokens)", 50, 1000, 300, 50)

    total = len(chosen) * len(temperatures) * repeats
    st.caption(f"{len(chosen)} models × {len(temperatures)} temperatures × {repeats} repeats = "
               f"{total} answers, about {max(1, round(total * SECONDS_PER_ANSWER / 60))} min. "
               "Close other apps. The experiment runs in the background, so you can switch pages, "
               "but keep the dashboard running.")

    if st.button("Start experiment", type="primary", icon=":material/play_arrow:"):
        if not chosen or not temperatures or not prompt.strip():
            st.warning("Choose at least one model and one temperature, and give a question.")
        elif job_status()["status"] == "running":
            st.warning("Another model run is in progress in the dashboard. Please wait until it finishes.")
        else:
            setup = {"models": chosen, "temperatures": temperatures, "repeats": repeats,
                     "test_id": test["test_id"] if test else None, "prompt": prompt}
            run_id = start_run("temperature", {"num_ctx": 4096, "num_predict": max_tokens},
                               notes=json.dumps(setup, ensure_ascii=False))
            steps = []
            for label in chosen:                                   # model by model: each loads once
                model = next(m for m in MODELS if m["label"] == label)
                for temperature in temperatures:
                    options = {"temperature": temperature, "num_ctx": 4096, "num_predict": max_tokens}
                    for repeat in range(1, repeats + 1):
                        steps.append((f"{label} · temperature {temperature:g} · repeat {repeat}/{repeats}",
                                      lambda model=model, options=options, repeat=repeat:
                                      run_and_save(run_id, model, prompt, options, test=test, repeat=repeat)))
            try:
                start_background_job("temperature", run_id, steps)
                st.session_state["temperature_run"] = run_id
            except BusyError as busy:
                finish(run_id, status="stopped")      # never started: don't leave it "in progress"
                st.warning(str(busy))

# ---------------- Progress (refreshed every 2 s while an experiment runs) ----------------
running_here = job_status()["status"] == "running" and job_status()["kind"] == "temperature"


@st.fragment(run_every=2 if running_here else None)
def show_progress():
    job = job_status()
    if job["kind"] == "temperature" and job["status"] == "running":
        st.progress(job["done"] / job["total"],
                    text=f"{job['text']} ({job['done'] + 1}/{job['total']})... you can switch pages, "
                         "the experiment keeps running.")
    elif running_here:
        st.rerun()                                  # the experiment just finished: redraw with the results
    elif job["kind"] == "temperature":
        for message in job["errors"]:
            st.error(message)


show_progress()

# ======================= Results =======================
st.subheader(":material/analytics: Results")
runs = temperature_runs()
if runs.empty:
    st.info("No temperature experiment yet. Set one up above and press Start experiment.")
    st.stop()


def run_name(run_id):
    run = runs[runs["run_id"] == run_id].iloc[0]
    setup = json.loads(run["notes"])
    question = setup["test_id"] or "own question"
    return f"Run {run_id} – {run['started'][:16].replace('T', ' ')} · {question} · {run['status']}"


ids = runs["run_id"].tolist()
start_index = ids.index(st.session_state["temperature_run"]) if st.session_state.get("temperature_run") in ids else 0
run_id = st.selectbox("Experiment", ids, index=start_index, format_func=run_name)
setup = json.loads(runs.loc[runs["run_id"] == run_id, "notes"].iloc[0])
answers = run_results(run_id)
if answers.empty:
    st.info("This experiment has no answers.")
    st.stop()

with st.expander("Question used"):
    st.text(setup["prompt"])

# ---- Summary per model and temperature ----
is_scored = answers["passed"].notna().any()
summary = (answers.groupby(["model_label", "temperature"])
           .agg(answers=("answer", "size"),
                different_answers=("answer", "nunique"),
                passed=("passed", "sum"),
                mean_tokens=("output_tokens", "mean"),
                tokens_spread=("output_tokens", "std"),
                speed=("tokens_per_s", "median"))
           .reset_index())
summary["model_label"] = pd.Categorical(summary["model_label"], list(MODEL_COLOURS))
summary = summary.sort_values(["model_label", "temperature"])

table = summary.rename(columns={"model_label": "Model", "temperature": "Temperature", "answers": "Answers",
                                "different_answers": "Distinct answers", "passed": "Passed",
                                "mean_tokens": "Mean length (tokens)", "tokens_spread": "Length spread",
                                "speed": "Speed (tok/s)"})
if not is_scored:
    table = table.drop(columns=["Passed"])
st.dataframe(table, hide_index=True, width="stretch",
             column_config={"Temperature": st.column_config.NumberColumn(format="%.1f"),
                            "Mean length (tokens)": st.column_config.NumberColumn(format="%.0f"),
                            "Length spread": st.column_config.NumberColumn(format="%.1f"),
                            "Speed (tok/s)": st.column_config.NumberColumn(format="%.1f")})
st.caption("Distinct answers: how many different texts came out of the repeats (1 = all identical, "
           "3 of 3 = every repeat different). "
           "Length spread: standard deviation of the answer length (0 = always the same length).")


def count_chart(column, y_title, key, y_max):
    """Grouped bars for counts (lines on top of each other would hide models with equal values)."""
    data = summary.assign(temp=summary["temperature"].map(lambda t: f"{t:g}"))
    fig = px.bar(data, x="temp", y=column, color="model_label", barmode="group", text_auto="d",
                 color_discrete_map=MODEL_COLOURS, category_orders={"model_label": list(MODEL_COLOURS)})
    fig.update_layout(height=300, margin=dict(l=0, r=0, t=10, b=0), legend_title=None,
                      xaxis_title="temperature", yaxis_title=y_title)
    fig.update_yaxes(range=[0, y_max + 0.3], dtick=1)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, key=key)


def line_chart(column, y_title, key):
    fig = px.line(summary, x="temperature", y=column, color="model_label", markers=True,
                  color_discrete_map=MODEL_COLOURS, category_orders={"model_label": list(MODEL_COLOURS)})
    fig.update_layout(height=300, margin=dict(l=0, r=0, t=10, b=0), legend_title=None,
                      xaxis_title="temperature", yaxis_title=y_title)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, key=key)


repeats_done = int(summary["answers"].max())
col1, col2 = st.columns(2)
with col1:
    st.markdown("**Variation: distinct answers out of the repeats**")
    count_chart("different_answers", f"distinct answers (of {repeats_done})", "variation", repeats_done)
with col2:
    if is_scored:
        st.markdown("**Quality: answers marked correct**")
        count_chart("passed", f"passed (of {repeats_done})", "quality", repeats_done)
    else:
        st.markdown("**Answer length**")
        line_chart("mean_tokens", "mean length (tokens)", "length")

with st.expander("Read every answer"):
    models_in_run = [m for m in MODEL_COLOURS if m in set(answers["model_label"])]
    model_shown = st.radio("Model", models_in_run, horizontal=True, key="answers_model")
    for temperature in sorted(answers["temperature"].unique()):
        st.markdown(f"**Temperature {temperature:g}**")
        rows = answers[(answers["model_label"] == model_shown) &
                       (answers["temperature"] == temperature)].sort_values("round")
        columns = st.columns(max(len(rows), 1))
        for column, (_, row) in zip(columns, rows.iterrows()):
            with column.container(border=True):
                verdict = ""
                if row["passed"] == 1:
                    verdict = " · :green[pass]"
                elif row["passed"] == 0:
                    verdict = " · :red[fail]"
                st.caption(f"Repeat {int(row['round'])} · {int(row['output_tokens'])} tokens{verdict}")
                st.code(row["answer"], language=None, wrap_lines=True)

st.caption("One question with a few repeats illustrates the effect of temperature; it is not a full "
           "benchmark, and another question could behave differently. These answers are saved as a "
           "'temperature' run and never mixed into the benchmark results.")
