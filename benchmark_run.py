"""Full benchmark run: every test, all 3 models, 3 rounds, with pre-heat and model-order rotation.
Set QUICK_MODE = True to check that the runner works (2 tests, 1 round, no pre-heat, ~2 minutes).
Results are saved after each model finishes, so a crash does not lose finished work:
into the database (results/benchmark.db) and into a JSON backup file."""
import json
import os
import time
from datetime import datetime

from slmbench.config import BENCHMARK_OPTIONS, MIN_AVAILABLE_RAM_MB, MODELS
from slmbench.dataset import build_prompt, load_dataset
from slmbench.ollama_runner import run_prompt, unload, warm_up
from slmbench.scoring import score_answer
from slmbench.storage import add_results, connect, create_run, create_tables, finish_run
from slmbench.system_monitor import available_ram_mb, find_runner_process

# ---------------- Settings ----------------
QUICK_MODE = True                     # True = short check run; False = the real benchmark
QUICK_TEST_IDS = ["GEN-CLS-01", "FIN-JSON-01"]
PREHEAT_MINUTES = 6
PREHEAT_PROMPT = "Write a short story about a lighthouse keeper."
ROUND_ORDERS = [[0, 1, 2],            # round 1: Llama, Qwen, Gemma
                [1, 2, 0],            # round 2: Qwen, Gemma, Llama
                [2, 0, 1]]            # round 3: Gemma, Llama, Qwen


def now_text():
    """Current date and time as text, e.g. 2026-12-19T14:05:31."""
    return datetime.now().isoformat(timespec="seconds")


def save(run, path):
    """Write the whole run (settings + all records so far) to the results file."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(run, f, indent=2, ensure_ascii=False)


def wait_for_unload(timeout_s=30):
    """Wait until the previous model's llama-server process has really closed (max 30 s).
    unload() only ASKS Ollama to free the model; closing the process can take a few seconds."""
    end_time = time.time() + timeout_s
    while time.time() < end_time:
        try:
            if find_runner_process() is None:
                return True
        except RuntimeError:             # more than one runner found: still closing
            pass
        time.sleep(0.5)
    return False


def preheat(model, minutes):
    """Keep the CPU busy with throwaway answers so every model is tested on a warm laptop."""
    print(f"Pre-heating for {minutes} min with {model['label']} (answers are thrown away)...")
    warm_up(model)
    end_time = time.time() + minutes * 60
    while time.time() < end_time:
        run_prompt(model, PREHEAT_PROMPT)
        minutes_left = max(0, (end_time - time.time()) / 60)
        print(f"  pre-heat: {minutes_left:.1f} min left")
    unload(model)


# ---------------- Prepare ----------------
dataset = load_dataset()
if QUICK_MODE:
    tests = [t for t in dataset["tests"] if t["test_id"] in QUICK_TEST_IDS]
    round_orders = ROUND_ORDERS[:1]
    preheat_minutes = 0
else:
    tests = dataset["tests"]
    round_orders = ROUND_ORDERS
    preheat_minutes = PREHEAT_MINUTES

started = datetime.now()
kind = "quick" if QUICK_MODE else "benchmark"
os.makedirs("results", exist_ok=True)
output_path = f"results/{kind}_{started.strftime('%Y%m%d_%H%M')}.json"

run = {"run_type": kind,
       "status": "in progress",
       "started": now_text(),
       "finished": None,
       "dataset_version": dataset["dataset_version"],
       "options": BENCHMARK_OPTIONS,
       "preheat_minutes": preheat_minutes,
       "round_orders": [[MODELS[i]["label"] for i in order] for order in round_orders],
       "records": []}

conn = connect()
create_tables(conn)
run_id = create_run(conn, kind, run["started"], dataset["dataset_version"], BENCHMARK_OPTIONS,
                    preheat_minutes, run["round_orders"], source_file=os.path.normpath(output_path))
conn.commit()
run["run_id"] = run_id

print(f"{kind.upper()} RUN | dataset {dataset['dataset_version']} | {len(tests)} tests | "
      f"{len(MODELS)} models | {len(round_orders)} rounds")
print(f"Database run_id: {run_id} | JSON backup: {output_path}\n")

# ---------------- Run ----------------
if preheat_minutes > 0:
    preheat(MODELS[round_orders[0][0]], preheat_minutes)

for round_number, order in enumerate(round_orders, start=1):
    for position, model_index in enumerate(order, start=1):
        model = MODELS[model_index]

        if not wait_for_unload():
            print("  WARNING: the previous model's process is still running")
        ram_before = available_ram_mb()
        ram_warning = ram_before < MIN_AVAILABLE_RAM_MB
        print(f"Round {round_number}, model {position}/3: {model['label']} | free RAM {ram_before:.0f} MB")
        if ram_warning:
            print(f"  WARNING: less than {MIN_AVAILABLE_RAM_MB} MB free - close other apps if you can")

        load_s = warm_up(model)
        print(f"  loaded in {load_s:.2f} s")
        block_records = []                        # this model's answers in this round

        for test_number, test in enumerate(tests, start=1):
            result = run_prompt(model, build_prompt(test))
            score = score_answer(test, result["answer"])

            record = {"round": round_number,
                      "position_in_round": position,
                      "model_label": model["label"],
                      "test_id": test["test_id"],
                      "category": test["category"],
                      "task_type": test["task_type"],
                      "timestamp": now_text(),
                      "free_ram_before_load_mb": ram_before,
                      "ram_warning": ram_warning,
                      "block_load_s": load_s}
            record.update(result)                 # adds answer, timings, tokens, RAM, CPU
            record["score"] = score
            run["records"].append(record)
            block_records.append(record)

            passed = {True: "PASS", False: "fail", None: "human"}[score["passed"]]
            speed = result["tokens_per_s"]
            speed_text = f"{speed:5.1f}" if speed is not None else "  n/a"
            print(f"  [{test_number:>2}/{len(tests)}] {test['test_id']:<12} {passed:<5} "
                  f"{speed_text} tok/s  finish={result['done_reason']}")

        unload(model)
        add_results(conn, run_id, block_records, BENCHMARK_OPTIONS)
        conn.commit()                             # save this block to the database
        save(run, output_path)                    # and to the JSON backup
        print(f"  saved ({len(run['records'])} records so far)\n")

# ---------------- Finish ----------------
run["status"] = "complete"
run["finished"] = now_text()
save(run, output_path)
finish_run(conn, run_id, "complete", run["finished"])
conn.commit()
conn.close()

minutes_taken = (datetime.now() - started).total_seconds() / 60
cut_off = [(r["model_label"], r["round"], r["test_id"]) for r in run["records"] if r["done_reason"] == "length"]
warnings = sum(1 for r in run["records"] if r["ram_warning"])
print(f"DONE in {minutes_taken:.1f} min | {len(run['records'])} records saved (database run_id {run_id}, backup {output_path})")
print("Answers cut off by the token limit:", cut_off if cut_off else "none")
print("Records measured with a low-RAM warning:", warnings)
