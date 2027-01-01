import ollama

NS_PER_SECOND = 1_000_000_000

MODELS = [
    {"name": "llama3.2:3b-instruct-q4_K_M", "supports_thinking": False},
    {"name": "qwen3.5:4b-q4_K_M", "supports_thinking": True},
    {"name": "gemma4:e2b-it-q4_K_M", "supports_thinking": True},
]

WARMUP_PROMPT = "Say hello in one sentence."
TEST_PROMPT = "Explain what a standing order is in two sentences."

OPTIONS = {
    "temperature": 0,
    "seed": 42,
    "num_ctx": 4096,
    "num_predict": 200,
}


def ns_to_seconds(nanoseconds):
    """Convert a duration from nanoseconds to seconds."""
    return nanoseconds / NS_PER_SECOND


def ask_model(model, prompt):
    """Send one prompt to one model, with thinking switched off where supported."""
    messages = [{"role": "user", "content": prompt}]
    if model["supports_thinking"]:
        return ollama.chat(model=model["name"], messages=messages,
                           options=OPTIONS, think=False)
    return ollama.chat(model=model["name"], messages=messages, options=OPTIONS)


def unload_model(model_name):
    """Ask the Ollama server to remove a model from RAM straight away."""
    ollama.generate(model=model_name, keep_alive=0)


results = []

for model in MODELS:
    print(f"--- {model['name']} ---")

    warmup = ask_model(model, WARMUP_PROMPT)
    load_s = ns_to_seconds(warmup.load_duration)
    print(f"Warm-up done (load time {load_s:.2f} s)")

    response = ask_model(model, TEST_PROMPT)
    answer = response.message.content
    eval_s = ns_to_seconds(response.eval_duration)

    result = {
        "model": model["name"],
        "load_s": load_s,
        "total_s": ns_to_seconds(response.total_duration),
        "output_tokens": response.eval_count,
        "tokens_per_s": response.eval_count / eval_s,
        "chars": len(answer),
        "chars_per_s": len(answer) / eval_s,
        "thinking_present": bool(response.message.thinking),
    }
    results.append(result)

    print(answer)
    print()

    unload_model(model["name"])

print("SUMMARY")
for r in results:
    print(f"{r['model']:<30} load {r['load_s']:5.2f} s | total {r['total_s']:5.2f} s | "
          f"{r['output_tokens']:3d} tokens | {r['tokens_per_s']:5.2f} tok/s | "
          f"{r['chars']:4d} chars | {r['chars_per_s']:6.1f} chars/s | "
          f"thinking: {r['thinking_present']}")