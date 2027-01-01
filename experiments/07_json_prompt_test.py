import json
import ollama

MODELS = [
    {"name": "llama3.2:3b-instruct-q4_K_M", "supports_thinking": False},
    {"name": "qwen3.5:4b-q4_K_M", "supports_thinking": True},
    {"name": "gemma4:e2b-it-q4_K_M", "supports_thinking": True},
]

OPTIONS = {
    "temperature": 0,
    "seed": 42,
    "num_ctx": 4096,
    "num_predict": 200,
}

PROMPT = """Extract the payment details from the text below.
Return ONLY a JSON object with exactly these keys:
- "payer": the person or company paying (string)
- "payee": the person or company receiving the money (string)
- "amount": the amount paid (number, without commas)
- "currency": the 3-letter ISO currency code (string)

Output rules:
- Do not use Markdown or code blocks (no ``` characters).
- Your response must start with { and end with }.
- Do not write any other text.

Text: On 3 March, Priya Sharma paid 2,500 rupees to Green Leaf Traders for office supplies."""

EXPECTED_KEYS = {"payer", "payee", "amount", "currency"}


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


for model in MODELS:
    print(f"--- {model['name']} ---")
    response = ask_model(model, PROMPT)
    answer = response.message.content

    print("Raw answer:")
    print(answer)

    try:
        data = json.loads(answer)
        print("Valid JSON (strict): True")
        print("Keys exactly as requested:", set(data.keys()) == EXPECTED_KEYS)
    except json.JSONDecodeError as error:
        print("Valid JSON (strict): False")
        print("Reason:", error)

    print()
    unload_model(model["name"])