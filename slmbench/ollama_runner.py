"""Sends prompts to Ollama and measures each request."""
import time

import ollama
import psutil

from slmbench.config import BENCHMARK_OPTIONS, WARMUP_PROMPT
from slmbench.system_monitor import MB, find_runner_process, logical_cpu_count

NS_PER_SECOND = 1_000_000_000


def ns_to_seconds(nanoseconds):
    """Convert nanoseconds to seconds; keep None if Ollama didn't report the value."""
    if nanoseconds is None:
        return None
    return nanoseconds / NS_PER_SECOND


def safe_divide(numerator, denominator):
    """Divide, but return None instead of crashing if a value is missing or zero."""
    if numerator is None or not denominator:
        return None
    return numerator / denominator


def _chat_stream(model, prompt, options):
    """Start a streamed chat request; send think=False only to models that support thinking."""
    messages = [{"role": "user", "content": prompt}]
    if model["supports_thinking"]:
        return ollama.chat(model=model["name"], messages=messages,
                           options=options, think=False, stream=True)
    return ollama.chat(model=model["name"], messages=messages,
                       options=options, stream=True)


def warm_up(model, options=BENCHMARK_OPTIONS):
    """Load the model with an unrelated prompt. Returns the load time in seconds."""
    last_chunk = None
    for chunk in _chat_stream(model, WARMUP_PROMPT, options):
        last_chunk = chunk
    return ns_to_seconds(last_chunk.load_duration)


def unload(model):
    """Remove the model from RAM immediately."""
    ollama.generate(model=model["name"], keep_alive=0)


def run_prompt(model, prompt, options=BENCHMARK_OPTIONS):
    """Send one prompt to an already-warm model and return all measurements as a dictionary."""
    runner = find_runner_process()
    if runner is None:
        raise RuntimeError("No model loaded. Call warm_up() first.")

    runner.cpu_percent(None)
    psutil.cpu_percent(None)
    peak_rss = runner.memory_info().rss

    answer_parts = []
    thinking_parts = []
    first_token_time = None
    final = None

    start = time.perf_counter()
    for chunk in _chat_stream(model, prompt, options):
        if first_token_time is None and chunk.message.content:
            first_token_time = time.perf_counter()
        answer_parts.append(chunk.message.content or "")
        if chunk.message.thinking:
            thinking_parts.append(chunk.message.thinking)
        peak_rss = max(peak_rss, runner.memory_info().rss)
        if chunk.done:
            final = chunk
    end = time.perf_counter()

    runner_cpu = runner.cpu_percent(None) / logical_cpu_count()
    system_cpu = psutil.cpu_percent(None)

    answer = "".join(answer_parts)
    eval_s = ns_to_seconds(final.eval_duration)

    return {
        "model": model["name"],
        "answer": answer,
        "thinking_present": len(thinking_parts) > 0,
        "done_reason": final.done_reason,
        "ttft_s": None if first_token_time is None else first_token_time - start,
        "wall_s": end - start,
        "load_s": ns_to_seconds(final.load_duration),
        "prompt_eval_s": ns_to_seconds(final.prompt_eval_duration),
        "eval_s": eval_s,
        "total_s": ns_to_seconds(final.total_duration),
        "prompt_tokens": final.prompt_eval_count,
        "output_tokens": final.eval_count,
        "tokens_per_s": safe_divide(final.eval_count, eval_s),
        "output_chars": len(answer),
        "chars_per_s": safe_divide(len(answer), eval_s),
        "peak_runner_ram_mb": peak_rss / MB,
        "runner_cpu_pct": runner_cpu,
        "system_cpu_pct": system_cpu,
    }