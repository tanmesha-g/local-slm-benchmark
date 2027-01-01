"""Reads RAM and CPU information from Windows using psutil."""
import psutil

MB = 1024 ** 2


def find_runner_process():
    """Return the single running llama-server process, or None if no model is loaded.

    Raises an error if more than one is running, because then we couldn't tell
    which model the measurements belong to.
    """
    runners = [proc for proc in psutil.process_iter(["name"])
               if (proc.info["name"] or "").lower().startswith("llama-server")]
    if len(runners) == 0:
        return None
    if len(runners) > 1:
        raise RuntimeError(f"{len(runners)} llama-server processes found. "
                           "Unload other models first so measurements aren't mixed.")
    return runners[0]


def available_ram_mb():
    """Return the RAM currently available on the whole system, in MB."""
    return psutil.virtual_memory().available / MB


def logical_cpu_count():
    """Return the number of logical CPUs (12 on this laptop)."""
    return psutil.cpu_count(logical=True)