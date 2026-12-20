"""Local hardware and FemoraX execution diagnostics."""

import os
import platform
import re
import subprocess

from .io.run_model import _executable
from .runtime import RuntimeSetupError


def _query(*command):
    try:
        return subprocess.check_output(
            command, text=True, errors="replace", stderr=subprocess.DEVNULL, timeout=4
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _physical_cores():
    if platform.system() == "Darwin":
        return _query("sysctl", "-n", "hw.physicalcpu") or "unknown"
    if platform.system() == "Linux":
        rows = _query("lscpu", "-p=SOCKET,CORE").splitlines()
        return len({row for row in rows if re.fullmatch(r"\d+,\d+", row)}) or "unknown"
    if platform.system() == "Windows":
        return _query("powershell.exe", "-NoProfile", "-Command",
                      "(Get-CimInstance Win32_Processor | Measure-Object NumberOfCores -Sum).Sum") or "unknown"
    return "unknown"


def _solver_summary(output):
    version = re.search(r"^FemoraX (\S+)", output, re.M)
    spaces = re.search(r"^execution spaces: (.+)$", output, re.M)
    current = re.search(r"^default space: (\S+) \(concurrency (\d+)", output, re.M)
    if not (version and spaces and current):
        return "FemoraX returned an unrecognized configuration. Check the solver version."

    backend, count = current.groups()
    enabled = spaces[1].split()
    gpu = [name for name in enabled if name.lower() in {"cuda", "hip", "sycl"}]
    mpi = re.search(r"^MPI: (enabled|disabled)$", output, re.M)
    pinning = re.search(r"^thread pinning: ([^(\n]+?)(?: \(.*\))?$", output, re.M)
    cpu = "Serial only" if "Serial" in enabled else "No CPU backend"
    if "OpenMP" in enabled:
        cpu = "OpenMP enabled"
    if backend in ("Serial", "OpenMP"):
        default = f"CPU · {count} thread{'s' if count != '1' else ''} ({backend})"
    else:
        default = backend
    lines = [f"FemoraX {version[1]}", f"  CPU threads    {cpu}"]
    if pinning:
        lines.append(f"  Thread pinning {pinning[1]}")
    lines += [
        f"  GPU backend    {', '.join(gpu) or 'None in this build'}",
        f"  MPI support    {mpi[1] if mpi else 'unknown'}",
        f"  model.run()    {default} · 1 process",
    ]
    return "\n".join(lines)


def info() -> None:
    """Print local hardware and the solver configuration used by model.run().

    Queries the selected FemoraX executable without building or running a model.
    Hardware counts describe the host and may exceed a job's CPU allocation.

    Returns:
        None. The report is printed to standard output.

    Example:
        >>> import femora as fm
        >>> fm.info()  # doctest: +SKIP
    """
    system = platform.system()
    print(f"Femora · {'macOS' if system == 'Darwin' else system} {platform.machine()}")
    print(f"  Physical cores {_physical_cores()}")
    print(f"  Logical CPUs   {os.cpu_count() or 'unknown'}")
    if system == "Darwin" and platform.machine() == "arm64":
        print("  Apple GPU      Unsupported by FemoraX")
    else:
        devices = _query("nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader")
        print(f"  NVIDIA GPU     {', '.join(devices.splitlines()) or 'Not detected or driver query unavailable'}")
    print()
    try:
        solver = _executable()
        result = subprocess.run(
            [str(solver), "info"], capture_output=True, text=True, errors="replace",
            timeout=15, check=True,
        )
    except RuntimeSetupError as error:
        print(f"FemoraX unavailable. {error}")
    except subprocess.TimeoutExpired:
        print("FemoraX did not respond within 15 seconds.")
    except subprocess.CalledProcessError as error:
        detail = (error.stderr or error.stdout or "").strip().splitlines()
        print(f"FemoraX failed to start (exit {error.returncode}).")
        if detail:
            print(detail[-1])
    except OSError as error:
        print(f"FemoraX could not start. {error}")
    else:
        print(_solver_summary(result.stdout))
