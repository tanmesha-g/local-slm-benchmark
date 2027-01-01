"""Playground: ask one model anything, with your own settings. Every answer is saved."""
import json

import streamlit as st

from slmbench.config import MIN_AVAILABLE_RAM_MB, MODELS
from slmbench.live_runs import BusyError, finish, one_live_job, run_and_save, start_run
from slmbench.queries import playground_history

st.set_page_config(page_title="Playground", layout="wide")
st.title(":material/chat: Playground")
st.caption("Ask one model anything. Every answer is saved with its settings as a 'playground' run, "
           "kept separate from the benchmark runs.")

# ---------------- Settings ----------------
col_model, col_temp, col_length = st.columns(3)
label = col_model.selectbox("Model", [m["label"] for m in MODELS])
temperature = col_temp.slider("Temperature", 0.0, 1.5, 0.7, 0.1,
                              help="0 = always the most likely next word (repeatable). "
                                   "Higher = more varied answers, but also more mistakes.")
max_tokens = col_length.slider("Answer length limit (tokens)", 50, 1000, 300, 50)
fixed_seed = st.checkbox("Fixed seed (42): the same settings give the same answer again")
prompt = st.text_area("Your question", height=120,
                      placeholder="e.g. Explain in two sentences what a standing order is.")

# ---------------- Generate ----------------
if st.button("Generate", type="primary", icon=":material/play_arrow:"):
    if not prompt.strip():
        st.warning("Type a question first.")
    else:
        model = next(m for m in MODELS if m["label"] == label)
        options = {"temperature": temperature, "num_ctx": 4096, "num_predict": max_tokens}
        if fixed_seed:
            options["seed"] = 42
        try:
            with one_live_job(), st.spinner(f"{label} is answering... (the first question may also load the model)"):
                run_id, status = None, "stopped"           # stays "stopped" if you leave the page mid-answer
                try:
                    run_id = start_run("playground", options)
                    st.session_state["playground_last"] = run_and_save(run_id, model, prompt, options)
                    status = "complete"
                except Exception as error:
                    status = "failed"                      # keep an honest record of the failed attempt
                    st.error(f"No answer: {error} – Is the Ollama app running?")
                finally:
                    if run_id is not None:
                        finish(run_id, status=status)
        except BusyError as busy:
            st.warning(str(busy))

# ---------------- The last answer (kept while you change settings) ----------------
last = st.session_state.get("playground_last")
if last:
    with st.container(border=True):
        st.markdown(f"**{last['model_label']}** · temperature {last['temperature']:g}")
        st.markdown(last["answer"].replace("$", "\\$"))         # \$ so prices are not read as maths
        if last["done_reason"] == "length":
            st.warning("The answer stopped at the length limit. Raise the limit to see the rest.")

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Time to first word", f"{last['ttft_s']:.2f} s")
    c2.metric("Total time", f"{last['wall_s']:.1f} s")
    c3.metric("Writing speed", f"{last['tokens_per_s']:.1f} tok/s" if last["tokens_per_s"] else "n/a")
    c4.metric("Answer length (tokens)", f"{last['output_tokens']}")
    c5.metric("Model RAM", f"{last['peak_runner_ram_mb']:,.0f} MB" if last["peak_runner_ram_mb"] else "n/a")
    if last["block_load_s"] > 0:
        st.caption(f"The model was loaded first ({last['block_load_s']:.1f} s); "
                   "that time is not counted in the answer's timings.")
    if last["ram_warning"]:
        st.caption(f"Less than {MIN_AVAILABLE_RAM_MB} MB of RAM was free before this answer, "
                   "so its timings may be slower than usual.")

# ---------------- History ----------------
st.subheader(":material/history: Recent Playground answers")
history = playground_history(10)
if history.empty:
    st.info("No Playground answers yet.")
else:
    history["Time"] = history["timestamp"].str.slice(5, 16).str.replace("T", " ")   # e.g. 12-26 14:09
    history["Seed"] = ["42" if "seed" in json.loads(o) else "random" for o in history["options_json"]]
    history["Finished"] = history["done_reason"].map({"stop": "complete", "length": "cut at limit"})
    columns = {"Time": "Time", "model_label": "Model", "temperature": "Temp", "Seed": "Seed",
               "ttft_s": "First word (s)", "wall_s": "Total (s)", "tokens_per_s": "tok/s",
               "output_tokens": "Tokens", "Finished": "Finished", "block_load_s": "Load before (s)",
               "peak_runner_ram_mb": "RAM (MB)", "prompt": "Question", "answer": "Answer"}
    st.dataframe(history[list(columns)].rename(columns=columns), width="stretch", hide_index=True,
                 column_config={"First word (s)": st.column_config.NumberColumn(format="%.2f"),
                                "Total (s)": st.column_config.NumberColumn(format="%.1f"),
                                "tok/s": st.column_config.NumberColumn(format="%.1f"),
                                "Load before (s)": st.column_config.NumberColumn(format="%.1f"),
                                "RAM (MB)": st.column_config.NumberColumn(format="%.0f")})
    st.caption("Click a Question or Answer cell to read it in full. 'Load before' is the loading "
               "time before the question (0 = the model was already in memory).")
