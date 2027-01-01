"""System monitor: a snapshot of what the laptop is doing right now."""
import ollama
import psutil
import streamlit as st

from slmbench.config import MIN_AVAILABLE_RAM_MB, MODELS
from slmbench.system_monitor import MB, find_runner_process

st.set_page_config(page_title="System monitor", layout="wide")
st.title(":material/memory: System monitor")
st.caption("A snapshot of this laptop right now. Press Refresh to take a new one.")
st.button("Refresh", icon=":material/refresh:")

# ---------------- CPU and RAM (whole laptop) ----------------
cpu_pct = psutil.cpu_percent(interval=0.5)      # measured over half a second
ram = psutil.virtual_memory()

col1, col2, col3 = st.columns(3)
col1.metric("CPU in use (whole laptop)", f"{cpu_pct:.0f} %")
col2.metric("RAM in use", f"{ram.used / 1024**3:.1f} GB", help=f"Out of {ram.total / 1024**3:.1f} GB")
col3.metric("RAM available", f"{ram.available / 1024**3:.1f} GB")

if ram.available / MB < MIN_AVAILABLE_RAM_MB:
    st.warning(f"Less than {MIN_AVAILABLE_RAM_MB} MB of RAM is free. Close other apps before loading a model.")

# ---------------- Model status ----------------
st.subheader(":material/smart_toy: Model status")
labels = {m["name"]: m["label"] for m in MODELS}     # Ollama tag -> readable name

try:
    loaded = ollama.ps().models                      # models the Ollama server has in memory
except Exception:
    loaded = None
    st.error("Cannot reach the Ollama server. Start the Ollama app, then press Refresh.")

if loaded is not None:
    if not loaded:
        st.info("No model is loaded right now. Ollama is running and waiting.")
    for m in loaded:
        st.success(f"Loaded: **{labels.get(m.model, m.model)}** (`{m.model}`)")

    try:
        runner = find_runner_process()               # the llama-server process that holds the model
    except RuntimeError:
        runner = None
        st.warning("More than one model process is running (one may still be closing). Press Refresh.")
    if runner is not None:
        st.metric("RAM used by the model process (llama-server)",
                  f"{runner.memory_info().rss / MB:,.0f} MB")

# ---------------- GPU ----------------
st.subheader(":material/developer_board: GPU")
st.info("Not measured. The models run on the CPU (no dedicated GPU), and the Intel Iris Xe "
        "integrated graphics have no reliable usage reading here, so no number is shown.")