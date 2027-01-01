"""Pilot run: every test, ONE model, ONE round.
Checks that the dataset, the engine and the scoring work together end to end.
These results are NOT benchmark results; they are saved only for inspection."""
import json
import os

from slmbench.config import MODELS
from slmbench.dataset import build_prompt, load_dataset
from slmbench.ollama_runner import run_prompt, unload, warm_up
from slmbench.scoring import score_answer

MODEL = MODELS[0]                     # Llama 3.2 3B (fastest)
OUTPUT_PATH = "results/pilot_run.json"

dataset = load_dataset()
print(f"Dataset version {dataset['dataset_version']}: {len(dataset['tests'])} tests | model: {MODEL['label']}")

load_s = warm_up(MODEL)
print(f"Loaded in {load_s:.2f} s\n")

records = []
for test in dataset["tests"]:
    result = run_prompt(MODEL, build_prompt(test))
    score = score_answer(test, result["answer"])
    records.append({"test_id": test["test_id"], "answer": result["answer"],
                    "score": score, "done_reason": result["done_reason"],
                    "output_tokens": result["output_tokens"], "wall_s": result["wall_s"]})

    passed = {True: "PASS", False: "fail", None: "human"}[score["passed"]]
    print(f"{test['test_id']:<12} {passed:<5} score={score['score']!s:<6} "
          f"tokens={result['output_tokens']:<4} finish={result['done_reason']:<6} "
          f"{result['wall_s']:5.1f} s")

unload(MODEL)

os.makedirs("results", exist_ok=True)
with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
    json.dump({"note": "PILOT RUN - not benchmark results", "model": MODEL["name"],
               "dataset_version": dataset["dataset_version"], "records": records},
              f, indent=2, ensure_ascii=False)

cut_off = [r["test_id"] for r in records if r["done_reason"] == "length"]
print(f"\nSaved all answers to {OUTPUT_PATH}")
print("Answers cut off by the 200-token limit:", cut_off if cut_off else "none")
