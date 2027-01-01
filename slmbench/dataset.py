"""Loads the benchmark dataset and builds the exact prompt each model receives."""
import json

DATASET_PATH = "data/benchmark_tests.json"


def load_dataset(path=DATASET_PATH):
    """Return the whole dataset file as a dictionary (version, notes and tests)."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def build_prompt(test):
    """Join instruction and input with one fixed template, the same for every test and model."""
    if test["input_text"]:
        return f"{test['instruction']}\n\nText:\n{test['input_text']}"
    return test["instruction"]
