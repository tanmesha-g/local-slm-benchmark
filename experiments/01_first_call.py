import ollama

MODEL = "llama3.2:3b-instruct-q4_K_M"
PROMPT = "Explain what a bank transfer is in two sentences."

response = ollama.chat(
    model=MODEL,
    messages=[{"role": "user", "content": PROMPT}],
)

print("ANSWER:")
print(response.message.content)

print()
print("RAW TIMING DATA FROM OLLAMA:")
print("total_duration    :", response.total_duration)
print("load_duration     :", response.load_duration)
print("prompt_eval_count :", response.prompt_eval_count)
print("eval_count        :", response.eval_count)
print("eval_duration     :", response.eval_duration)
