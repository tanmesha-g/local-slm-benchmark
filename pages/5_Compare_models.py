"""Compare models: the same question to several models, one after another, answers side by side.
The job runs in the background, so it keeps going if you switch to another page."""
import pandas as pd
import plotly.express as px
import streamlit as st

from slmbench.config import MODELS
from slmbench.dashboard_style import MODEL_COLOURS
from slmbench.live_runs import BusyError, finish, job_status, run_and_save, start_background_job, start_run
from slmbench.queries import latest_run_id, run_results

st.set_page_config(page_title="Compare models", layout="wide")
st.title(":material/compare: Compare models")
st.caption("One question, the same settings for every model. Models answer one after another "
           "(only one is in memory at a time), and every answer is saved as a 'comparison' run. "
           "The job runs in the background: you can switch pages while it works.")

# ---------------- Settings ----------------
labels = [m["label"] for m in MODELS]
chosen = st.multiselect("Models", labels, default=labels)
col_temp, col_length = st.columns(2)
temperature = col_temp.slider("Temperature", 0.0, 1.5, 0.0, 0.1,
                              help="0 (the default) gives each model's most likely answer, "
                                   "which makes the comparison fair and repeatable.")
max_tokens = col_length.slider("Answer length limit (tokens)", 50, 1000, 300, 50)
prompt = st.text_area("Question for all models", height=120,
                      placeholder="e.g. A customer paid twice for the same invoice. What should happen next?")

# ---------------- Compare: hand the job to the background worker ----------------
if st.button("Compare", type="primary", icon=":material/play_arrow:"):
    if not prompt.strip():
        st.warning("Type a question first.")
    elif not chosen:
        st.warning("Choose at least one model.")
    elif job_status()["status"] == "running":
        st.warning("Another model run is in progress in the dashboard. Please wait until it finishes.")
    else:
        options = {"temperature": temperature, "seed": 42, "num_ctx": 4096, "num_predict": max_tokens}
        run_id = start_run("comparison", options)
        steps = []
        for number, label in enumerate(chosen, start=1):
            model = next(m for m in MODELS if m["label"] == label)
            steps.append((f"{label} is answering ({number}/{len(chosen)})",
                          lambda model=model: run_and_save(run_id, model, prompt, options)))
        try:
            start_background_job("comparison", run_id, steps)
        except BusyError as busy:
            finish(run_id, status="stopped")          # never started: don't leave it "in progress"
            st.warning(str(busy))


# ---------------- Progress and results (refreshed every 2 s while a comparison runs) ----------------
job = job_status()
running_here = job["status"] == "running" and job["kind"] == "comparison"


@st.fragment(run_every=2 if running_here else None)
def progress_and_results():
    job = job_status()
    if job["kind"] == "comparison" and job["status"] == "running":
        st.progress(job["done"] / job["total"],
                    text=f"{job['text']}... you can switch pages, the job keeps running.")
    elif running_here:
        st.rerun()                                  # the job just finished: redraw the whole page once

    run_id = latest_run_id("comparison")
    if run_id is None:
        return
    answers = run_results(run_id)
    if job["kind"] == "comparison" and job["run_id"] == run_id:
        for message in job["errors"]:
            st.error(f"No answer from {message}")
    if answers.empty:
        return

    st.markdown(f"**Latest comparison** (run {run_id}) · **Question:** {answers['prompt'].iloc[0]}")
    answers = answers.sort_values("result_id")
    columns = st.columns(len(answers))
    for column, (_, r) in zip(columns, answers.iterrows()):
        with column.container(border=True):
            st.markdown(f'<div style="height:4px;background:{MODEL_COLOURS[r["model_label"]]};'
                        'border-radius:2px"></div>', unsafe_allow_html=True)
            st.markdown(f"**{r['model_label']}** · temperature {r['temperature']:g}")
            st.markdown(r["answer"].replace("$", "\\$"))
            if r["done_reason"] == "length":
                st.warning("Stopped at the length limit.")
            speed = f"{r['tokens_per_s']:.1f} tok/s" if r["tokens_per_s"] else "speed n/a"
            st.caption(f"First word {r['ttft_s']:.2f} s · total {r['wall_s']:.1f} s · "
                       f"{speed} · {int(r['output_tokens'])} tokens"
                       + (f" · loaded first ({r['block_load_s']:.1f} s)" if r["block_load_s"] > 0 else ""))

    # ---- Timing chart: the same numbers, side by side ----
    rows = []
    for _, r in answers.iterrows():
        rows.append({"model": r["model_label"], "measure": "First word (s)", "value": r["ttft_s"]})
        rows.append({"model": r["model_label"], "measure": "Whole answer (s)", "value": r["wall_s"]})
    fig = px.bar(pd.DataFrame(rows), x="measure", y="value", color="model", barmode="group",
                 text_auto=".2f", color_discrete_map=MODEL_COLOURS,
                 category_orders={"model": answers["model_label"].tolist()})
    fig.update_layout(height=300, margin=dict(l=0, r=0, t=10, b=0), legend_title=None,
                      xaxis_title=None, yaxis_title="seconds")
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    st.caption("One question, one answer per model: useful for a quick look, not a benchmark result. "
               "Answer lengths differ, so the whole-answer time is not a pure speed comparison. "
               "Loading time is never included.")


progress_and_results()
