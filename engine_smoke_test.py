"""Quick end-to-end check that the slmbench engine works for all three models."""
from slmbench.config import MODELS, MIN_AVAILABLE_RAM_MB
from slmbench.ollama_runner import run_prompt, unload, warm_up
from slmbench.system_monitor import available_ram_mb

TEST_PROMPT = "Explain what a direct debit is in three sentences."

for model in MODELS:
    print(f"=== {model['label']} ===")
    load_s = warm_up(model)
    free_mb = available_ram_mb()
    print(f"Loaded in {load_s:.2f} s | available RAM after loading: {free_mb:.0f} MB")
    if free_mb < MIN_AVAILABLE_RAM_MB:
        print("WARNING: low available RAM - results may be slowed down by swapping to disk.")

    result = run_prompt(model, TEST_PROMPT)
    for key, value in result.items():
        if key != "answer":
            print(f"  {key:<20}: {value}")
    print()
    unload(model)