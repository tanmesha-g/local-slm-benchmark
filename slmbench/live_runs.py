"""Running a model live from the dashboard: one model in memory at a time, every answer saved."""
import threading
import time
from contextlib import contextmanager
from datetime import datetime

import ollama

from slmbench.config import MIN_AVAILABLE_RAM_MB
from slmbench.ollama_runner import run_prompt, warm_up
from slmbench.scoring import score_answer
from slmbench.storage import add_results, connect, create_run, create_tables, finish_run
from slmbench.system_monitor import available_ram_mb, find_runner_process


# One lock shared by every page and browser tab of this dashboard: only one live model job at a time,
# so two jobs can't unload each other's models, overfill the RAM or share the CPU (unfair timings).
_LIVE_JOB_LOCK = threading.Lock()


class BusyError(RuntimeError):
    """Raised when another live model job is already running in the dashboard."""


@contextmanager
def one_live_job():
    """Use as  `with one_live_job():`  around a whole Playground / Compare / Temperature job."""
    if not _LIVE_JOB_LOCK.acquire(blocking=False):        # don't wait: tell the user straight away
        raise BusyError("Another model run is in progress in the dashboard (maybe in another tab). "
                        "Please wait until it finishes, then try again.")
    try:
        yield
    finally:
        _LIVE_JOB_LOCK.release()                          # always freed, even after an error


def now_text():
    return datetime.now().isoformat(timespec="seconds")


def loaded_models():
    """Names of the models Ollama has in memory right now."""
    return [m.model for m in ollama.ps().models]


def make_room_for(model_name, timeout_s=30):
    """Unload every other model and wait (max 30 s) until its process has closed.
    Returns True when only the wanted model (or nothing) is left in memory."""
    for name in loaded_models():
        if name != model_name:
            ollama.generate(model=name, keep_alive=0)       # ask Ollama to free that model

    end_time = time.time() + timeout_s
    while time.time() < end_time:
        try:
            find_runner_process()                          # raises if 2 model processes still exist
            if all(name == model_name for name in loaded_models()):
                return True
        except RuntimeError:
            pass
        time.sleep(0.5)
    return False


def start_run(run_type, options, notes=None):
    """Create a runs row for a live experiment (e.g. 'playground') and return its run_id."""
    conn = connect()
    create_tables(conn)
    run_id = create_run(conn, run_type, now_text(), options=options, notes=notes)
    conn.commit()
    conn.close()
    return run_id


def run_and_save(run_id, model, prompt, options, test=None, repeat=None):
    """Free the RAM, ask one model one question, save the answer with all its measurements.
    If a benchmark test is given, the answer is also marked by scoring.py and saved with its score.
    repeat (1, 2, 3 ...) numbers repeated answers to the same question; it is stored in the round column."""
    if not make_room_for(model["name"]):
        raise RuntimeError("another model is still closing - try again in a few seconds")
    ram_before = available_ram_mb()

    load_s = 0.0
    if model["name"] not in loaded_models():
        load_s = warm_up(model)            # run_prompt needs the model loaded first (as in the benchmark)

    result = run_prompt(model, prompt, options)

    record = {"model_label": model["label"], "prompt": prompt, "timestamp": now_text(),
              "free_ram_before_load_mb": ram_before, "ram_warning": ram_before < MIN_AVAILABLE_RAM_MB,
              "block_load_s": load_s, "temperature": options["temperature"], "round": repeat}
    record.update(result)
    if test is not None:
        record.update({"test_id": test["test_id"], "category": test["category"],
                       "task_type": test["task_type"], "score": score_answer(test, result["answer"])})

    conn = connect()
    add_results(conn, run_id, [record], options)
    conn.commit()
    conn.close()
    return record


def finish(run_id, status="complete"):
    """Mark a live run as ended: 'complete', or 'failed' if no answer came back."""
    conn = connect()
    finish_run(conn, run_id, status, now_text())
    conn.commit()
    conn.close()


# ---------------- Background jobs (keep running when you switch pages) ----------------
# A Streamlit page's script stops when you leave the page, so long jobs (Compare, Temperature)
# run in a separate background thread instead. The page only shows this shared progress record.
_progress_lock = threading.Lock()          # protects _JOB while the worker and pages read/write it
_JOB = {"kind": None, "status": "idle", "done": 0, "total": 0, "text": "", "run_id": None, "errors": []}


def job_status():
    """A copy of the background job's progress (safe to read from any page)."""
    with _progress_lock:
        return dict(_JOB, errors=list(_JOB["errors"]))


def _update_job(**changes):
    with _progress_lock:
        _JOB.update(changes)


def start_background_job(kind, run_id, steps):
    """Run steps (a list of (description, function) pairs) one by one in a background thread.
    Takes the live-job lock first, so nothing else can ask a model until the job ends."""
    if not _LIVE_JOB_LOCK.acquire(blocking=False):
        raise BusyError("Another model run is in progress in the dashboard. "
                        "Please wait until it finishes, then try again.")
    _update_job(kind=kind, status="running", done=0, total=len(steps), text="Starting...",
                run_id=run_id, errors=[])

    def worker():
        status = "stopped"
        errors = []
        try:
            for number, (description, step) in enumerate(steps):
                _update_job(done=number, text=description)
                try:
                    step()
                except Exception as error:            # one failed answer doesn't stop the others
                    errors.append(f"{description}: {error}")
                    _update_job(errors=list(errors))
            status = "complete" if not errors else "failed"
        finally:
            finish(run_id, status=status)             # always record how the run ended
            _update_job(status=status, done=len(steps), text="Finished")
            _LIVE_JOB_LOCK.release()                  # free the dashboard for the next job

    threading.Thread(target=worker, daemon=True).start()
