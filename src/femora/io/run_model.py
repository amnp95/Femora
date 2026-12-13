"""Local execution through the FemoraX command-line interface."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

import h5py

from femora.results.run import RunResults, load
from femora.runtime import RuntimeExecutionError, RuntimeSetupError


def _executable() -> Path:
    """Find an explicit override, packaged binary, sibling build or PATH command."""
    name = "femorax.exe" if os.name == "nt" else "femorax"
    override = os.environ.get("FEMORA_FEMORAX")
    if override:
        resolved = shutil.which(os.path.expanduser(override))
        if not resolved:
            raise RuntimeSetupError(f"FEMORA_FEMORAX is not executable: {override}")
        return Path(resolved).resolve()

    package = Path(__file__).resolve().parents[1]
    candidates = [package / "bin" / name]
    # Only look outside the package in a source checkout.
    if package.parent.name == "src" and (package.parents[1] / "pyproject.toml").is_file():
        build = package.parents[2] / "FemoraX" / "build"
        for preset in ("macos", "macos-openmp", "cpu-release", "cpu-debug"):
            candidates.append(build / preset / "src" / "app" / name)
    for path in candidates:
        if path.is_file() and os.access(path, os.X_OK):
            return path
    system = shutil.which(name)
    if system:
        return Path(system).resolve()
    raise RuntimeSetupError(
        "FemoraX was not found. Install a Femora wheel with the solver for this platform "
        "or set FEMORA_FEMORAX to a development executable."
    )


def _prepare(model, model_file: Path):
    """Read only exported recorder attributes and resolve external motion paths."""
    outputs = {}
    names = {}
    paths = set()
    root = model_file.parent
    with h5py.File(model_file, "r+") as source:
        for pattern in source.get("patterns", {}).values():
            if pattern.attrs["type"] == "H5DRM":
                motion = Path(pattern.attrs["file"])
                if not motion.is_absolute():
                    pattern.attrs["file"] = str(motion.resolve())
        for tag, group in source.get("recorders", {}).items():
            recorder = model.recorder.get(int(tag))
            attrs = group.attrs
            raw = attrs["file"]
            path = (root / raw.replace("$pid", "0")).resolve()
            if not path.is_relative_to(root):
                raise ValueError(f"Use a relative recorder path inside the run directory: {raw}")
            name = getattr(recorder, "name", None) or Path(raw).stem.removesuffix("$pid")
            if not name or name in outputs:
                raise ValueError(f"Each active recorder needs a unique name: {name!r}")
            if path in paths or path in (model_file, root / "run.log", root / "results.json"):
                raise ValueError(f"Conflicting recorder file: {path}")
            paths.add(path)
            names[recorder] = name
            outputs[name] = {
                "format": attrs["type"].lower(),
                "path": path.relative_to(root).as_posix(),
                "responses": attrs.get("responses", attrs.get("response", "")).split(),
            }
        # Write only the structural index. No response files are opened here.
        for recorder, name in names.items():
            building = getattr(recorder, "_building", None)
            if building is None:
                continue
            from femora.results.building import write_building_metadata
            index = root / f"building-{recorder.tag}.structure.h5"
            if index in paths:
                raise ValueError(f"Recorder path conflicts with building metadata: {index}")
            metadata = building._results_metadata(
                model, recording=recorder._building_spec, units=recorder._building_units,
            )
            write_building_metadata(index, metadata)
            outputs[name]["building"] = dict(name=building.name_prefix, metadata=index.name)
    return outputs, names


def run_model(model, *, output_dir=None, show_output=False) -> RunResults:
    """Export and run in a fresh directory, publishing metadata only on success.

    Args:
        model: Assembled model with a process.
        output_dir: Optional parent folder for the run.
        show_output: Echo the solver log to stdout.

    Returns:
        RunResults: A lightweight index of the completed run.
    """
    solver = _executable()
    parent = Path(output_dir or model.model_path or ".").resolve()
    parent.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="femora-", dir=parent))
    model_file = root / "model.femorax.h5"
    log = root / "run.log"
    model.export(str(model_file))
    outputs, names = _prepare(model, model_file)
    start = time.monotonic()
    error = False
    with log.open("w", encoding="utf-8", buffering=1) as stream:
        try:
            with subprocess.Popen(
                [str(solver), "run", model_file.name], cwd=root,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
            ) as process:
                for line in process.stdout:
                    stream.write(line)
                    error |= "FEMORA_PROGRESS|ERROR" in line
                    if show_output:
                        print(line, end="", flush=True)
        except OSError as exc:
            raise RuntimeExecutionError(f"Could not run {solver}: {exc}. See {log}") from exc
    elapsed = time.monotonic() - start
    if process.returncode or error:
        raise RuntimeExecutionError(f"FemoraX failed (exit {process.returncode}). See {log}")
    for name, entry in outputs.items():
        if not (root / entry["path"]).is_file():
            raise RuntimeExecutionError(f"No output for recorder {name!r}. See {log}")

    manifest = root / "results.json"
    data = {
        "version": 1,
        "status": "completed",
        "solver": "FemoraX",
        "model_file": model_file.name,
        "log_file": log.name,
        "elapsed_time": elapsed,
        "recorders": outputs,
    }
    manifest.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    result = load(manifest)
    result._names.update(names)
    return result
