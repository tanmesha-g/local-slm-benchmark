import ollama

MODEL = "llama3.2:3b-instruct-q4_K_M"
PROMPT = "Explain what a bank transfer is in two sentences."

NS_PER_SECOND = 1_000_000_000


def ns_to_seconds(nanoseconds):
    """Convert a duration from nanoseconds to seconds."""
    return nanoseconds / NS_PER_SECOND


response = ollama.chat(
    model=MODEL,
    messages=[{"role": "user", "content": PROMPT}],
)

total_s = ns_to_seconds(response.total_duration)
load_s = ns_to_seconds(response.load_duration)
prompt_eval_s = ns_to_seconds(response.prompt_eval_duration)
eval_s = ns_to_seconds(response.eval_duration)

output_tokens_per_s = response.eval_count / eval_s
answer_chars = len(response.message.content)

print("ANSWER:")
print(response.message.content)
print()
print(f"Total time       : {total_s:.2f} s")
print(f"  Load time      : {load_s:.2f} s")
print(f"  Reading prompt : {prompt_eval_s:.2f} s  ({response.prompt_eval_count} tokens)")
print(f"  Writing answer : {eval_s:.2f} s  ({response.eval_count} tokens)")
print(f"Writing speed    : {output_tokens_per_s:.2f} tokens/s")
print(f"Answer length    : {answer_chars} characters")