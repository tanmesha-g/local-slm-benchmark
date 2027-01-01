import ollama

MODEL = "llama3.2:3b-instruct-q4_K_M"
PROMPT = "Explain what a credit card chargeback is in two sentences."
NS_PER_SECOND = 1_000_000_000

OPTIONS = {
    "temperature": 0,
    "seed": 42,
    "num_ctx": 4096,
    "num_predict": 200,
}


def ns_to_seconds(nanoseconds):
    """Convert a duration from nanoseconds to seconds."""
    return nanoseconds / NS_PER_SECOND


answers = []

for run_number in range(1, 4):
    response = ollama.chat(
        model=MODEL,
        messages=[{"role": "user", "content": PROMPT}],
        options=OPTIONS,
    )
    answer = response.message.content
    answers.append(answer)

    load_s = ns_to_seconds(response.load_duration)
    eval_s = ns_to_seconds(response.eval_duration)
    speed = response.eval_count / eval_s

    print(f"Run {run_number}: load {load_s:.2f} s | "
          f"{response.eval_count} tokens | {speed:.2f} tokens/s | "
          f"{len(answer)} characters")

print()
print("ANSWER FROM RUN 1:")
print(answers[0])
print()

unique_answers = set(answers)
print("Number of different answers:", len(unique_answers))
print("All three answers identical?", len(unique_answers) == 1)