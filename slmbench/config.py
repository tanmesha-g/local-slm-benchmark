"""Central settings for the benchmark. Change settings here, not in the code."""

MODELS = [
    {"name": "llama3.2:3b-instruct-q4_K_M", "label": "Llama 3.2 3B", "supports_thinking": False},
    {"name": "qwen3.5:4b-q4_K_M", "label": "Qwen 3.5 4B", "supports_thinking": True},
    {"name": "gemma4:e2b-it-q4_K_M", "label": "Gemma 4 E2B", "supports_thinking": True},
]

BENCHMARK_OPTIONS = {
    "temperature": 0,
    "seed": 42,
    "num_ctx": 4096,
    "num_predict": 200,
}

WARMUP_PROMPT = "Say hello in one sentence."

# Phase 1 pass rule: at least ~3 GB of RAM should stay free while a model is loaded
MIN_AVAILABLE_RAM_MB = 3000