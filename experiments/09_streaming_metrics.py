import time
import ollama
import psutil

MODEL = "llama3.2:3b-instruct-q4_K_M"
WARMUP_PROMPT = "Say hello in one sentence."
TEST_PROMPT = "Explain what a direct debit is in three sentences."
OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 200}

NS_PER_SECOND = 1_000_000_000
MB = 1024 ** 2


def ns_to_seconds(nanoseconds):
    """Convert a duration from nanoseconds to seconds."""
    return nanoseconds / NS_PER_SECOND


def find_runner_processes():
    """Return all running llama-server processes (one per loaded model)."""
    runners = []
    for proc in psutil.process_iter(["name"]):
        name = proc.info["name"] or ""
        if name.lower().startswith("llama-server"):
            runners.append(proc)
    return runners


# 1. Warm-up: loads the model, so its runner process exists before we measure
ollama.chat(model=MODEL,
            messages=[{"role": "user", "content": WARMUP_PROMPT}],
            options=OPTIONS)

runner = find_runner_processes()[0]
logical_cpus = psutil.cpu_count(logical=True)

# 2. Start the CPU measurement window (the first call always returns 0)
runner.cpu_percent(None)
psutil.cpu_percent(None)

peak_rss = runner.memory_info().rss
answer_parts = []
first_token_time = None
final = None

# 3. Send the test prompt as a stream and time it
start = time.perf_counter()
stream = ollama.chat(model=MODEL,
                     messages=[{"role": "user", "content": TEST_PROMPT}],
                     options=OPTIONS,
                     stream=True)

for chunk in stream:
    if first_token_time is None and chunk.message.content:
        first_token_time = time.perf_counter()
    answer_parts.append(chunk.message.content)
    peak_rss = max(peak_rss, runner.memory_info().rss)
    if chunk.done:
        final = chunk

end = time.perf_counter()

# 4. Close the CPU measurement window and calculate results
runner_cpu = runner.cpu_percent(None) / logical_cpus
system_cpu = psutil.cpu_percent(None)
answer = "".join(answer_parts)

ttft_s = first_token_time - start
wall_s = end - start
ollama_before_writing_s = ns_to_seconds(final.load_duration + final.prompt_eval_duration)

print(answer)
print()
print(f"Time to first token (Python)        : {ttft_s:.2f} s")
print(f"Ollama load + prompt reading        : {ollama_before_writing_s:.2f} s")
print(f"Wall-clock time (Python)            : {wall_s:.2f} s")
print(f"Ollama total_duration               : {ns_to_seconds(final.total_duration):.2f} s")
print(f"Writing speed                       : "
      f"{final.eval_count / ns_to_seconds(final.eval_duration):.2f} tokens/s")
print(f"Peak runner RAM (working set)       : {peak_rss / MB:.0f} MB")
print(f"Runner CPU (average, % of all CPU)  : {runner_cpu:.0f} %")
print(f"System CPU (average, all processes) : {system_cpu:.0f} %")