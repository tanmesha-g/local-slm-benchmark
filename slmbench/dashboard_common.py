"""Pieces shared by several dashboard pages: cached database reads and the run picker."""
import json
from datetime import datetime

import streamlit as st

from slmbench.dataset import load_dataset
from slmbench.queries import benchmark_runs, run_results, run_rubric_scores


@st.cache_data(ttl=60)
def load_runs():
    return benchmark_runs()


@st.cache_data(ttl=60)
def load_results(run_id):
    return run_results(run_id)


@st.cache_data(ttl=60)
def load_rubric(run_id):
    return run_rubric_scores(run_id)


@st.cache_data
def load_tests():
    """The benchmark questions and expected answers, by test ID (the file never changes during a session)."""
    return {t["test_id"]: t for t in load_dataset()["tests"]}


def choose_run():
    """Show the run dropdown and the settings line; return the chosen run_id.
    If there is no complete benchmark run yet, show how to start one and stop the page."""
    runs = load_runs()
    if runs.empty:
        st.info("No complete benchmark run yet. Start one in the terminal with:  python benchmark_run.py")
        st.stop()

    def run_name(run_id):
        run = runs[runs["run_id"] == run_id].iloc[0]
        day = datetime.fromisoformat(run["started"]).strftime("%d %b %Y")
        return f"Run {run_id} – {day} (dataset {run['dataset_version']})"

    run_id = st.selectbox("Run", runs["run_id"].tolist(), format_func=run_name)
    run = runs[runs["run_id"] == run_id].iloc[0]
    options = json.loads(run["options_json"])
    st.caption(f"Temperature {options['temperature']} · seed {options['seed']} · "
               f"pre-heat {run['preheat_minutes']:g} min · 3 rounds, rotated model order. "
               "Every number on this page comes from this run only.")
    return run_id
