import ollama
import psutil

MODEL = "llama3.2:3b-instruct-q4_K_M"


def find_runner_processes():
    """Return all running llama-server processes (one per loaded model)."""
    runners = []
    for proc in psutil.process_iter(["name"]):
        name = proc.info["name"] or ""
        if name.lower().startswith("llama-server"):
            runners.append(proc)
    return runners


# Make sure the model is loaded (same context size as our benchmark settings)
ollama.chat(
    model=MODEL,
    messages=[{"role": "user", "content": "Say hello."}],
    options={"num_ctx": 4096, "num_predict": 20},
)

runners = find_runner_processes()
print("Runner processes found:", len(runners))
for proc in runners:
    mem = proc.memory_info()
    print(f"PID {proc.pid}: working set {mem.rss / 1024**2:.0f} MB, "
          f"private {mem.private / 1024**2:.0f} MB")

vm = psutil.virtual_memory()
print(f"System RAM: total {vm.total / 1024**3:.1f} GB, "
      f"used {vm.used / 1024**3:.1f} GB, "
      f"available {vm.available / 1024**3:.1f} GB ({vm.percent}% used)")
print("Logical CPUs:", psutil.cpu_count(logical=True),
      "| Physical cores:", psutil.cpu_count(logical=False))