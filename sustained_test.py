"""Sustained-load test: does generation speed drop as the laptop heats up?"""
import time

from slmbench.config import MODELS
from slmbench.ollama_runner import run_prompt, unload, warm_up

MODEL = MODELS[0]          # Llama 3.2 3B
DURATION_S = 10 * 60       # 10 minutes
PROMPTS = [
    "Explain what a direct debit is in three sentences.",
    "Explain what a standing order is in three sentences.",
]

warm_up(MODEL)
speeds = []
start = time.perf_counter()
request_number = 0

while time.perf_counter() - start < DURATION_S:
    prompt = PROMPTS[request_number % 2]
    result = run_prompt(MODEL, prompt)
    elapsed_min = (time.perf_counter() - start) / 60
    speeds.append(result["tokens_per_s"])
    request_number += 1
    print(f"Request {request_number:3d} | {elapsed_min:5.1f} min | "
          f"{result['tokens_per_s']:5.2f} tok/s | CPU {result['runner_cpu_pct']:3.0f} %")

unload(MODEL)

first_avg = sum(speeds[:5]) / 5
last_avg = sum(speeds[-5:]) / 5
change_pct = (last_avg - first_avg) / first_avg * 100

print()
print(f"Total requests: {len(speeds)}")
print(f"Average speed, first 5 requests: {first_avg:.2f} tok/s")
print(f"Average speed, last 5 requests : {last_avg:.2f} tok/s")
print(f"Change: {change_pct:+.1f} %")