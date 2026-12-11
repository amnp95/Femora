# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Write one Femora model for OpenSees and for FemoraX, and run whichever is configured.

The verification cases share these steps. A case builds its model once, with
purpose stages (``model.analysis.gravity``, ``static``, ``dynamic``), then calls
``export_both`` to write ``opensees/<name>.tcl`` and ``femorax/<name>.femorax.h5``
under its output folder, each with its recorders in a ``results`` folder of its
own, and ``run_both`` to run the solvers named by ``FEMORA_OPENSEES`` (an
OpenSees executable) and ``FEMORA_FEMORAX`` (a ``femorax`` executable). A solver
that is not configured is skipped; its results are then read from a previous
run if present.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import femora as fm


@dataclass(frozen=True)
class Backends:
    """Where the two runs of one verification case live."""

    root: Path
    name: str

    @property
    def opensees_dir(self) -> Path:
        """Folder of the OpenSees run (its Tcl and its ``results``)."""
        return self.root / "opensees"

    @property
    def femorax_dir(self) -> Path:
        """Folder of the FemoraX run (its model file and its ``results``)."""
        return self.root / "femorax"

    @property
    def tcl(self) -> Path:
        """The OpenSees Tcl file."""
        return self.opensees_dir / f"{self.name}.tcl"

    @property
    def model_file(self) -> Path:
        """The FemoraX model file."""
        return self.femorax_dir / f"{self.name}.femorax.h5"

    def results(self, backend: str, pattern: str) -> Path:
        """Return a recorder file pattern of one backend's run.

        Args:
            backend: ``"opensees"`` or ``"femorax"``.
            pattern: File name pattern inside the run's ``results`` folder.
        """
        folder = self.opensees_dir if backend == "opensees" else self.femorax_dir
        return folder / "results" / pattern


def export_both(model: fm.Model, root: Path, name: str, opensees: bool = True) -> Backends:
    """Write the model for OpenSees (Tcl) and for FemoraX (model file).

    The results folder is set to the relative ``results`` before each export, so
    each solver writes its recorders below its own run folder.

    Args:
        model: The assembled Femora model with its process.
        root: Output folder of the case.
        name: Base name of the two files.
        opensees: Write the Tcl too; False for a model OpenSees cannot express
            (staged construction), which FemoraX alone then runs.

    Returns:
        Backends: The run folders and file names.
    """
    runs = Backends(Path(root).resolve(), name)
    runs.opensees_dir.mkdir(parents=True, exist_ok=True)
    runs.femorax_dir.mkdir(parents=True, exist_ok=True)
    model.set_results_folder("results")
    if opensees:
        model.export_to_tcl(filename=str(runs.tcl), progress_callback=lambda *_: None)
    model.export(str(runs.model_file))
    return runs


def _run(command: list, cwd: Path, log: Path) -> None:
    (cwd / "results").mkdir(exist_ok=True)
    with open(log, "w") as out:
        completed = subprocess.run(command, cwd=cwd, stdout=out, stderr=subprocess.STDOUT, check=False)
    text = log.read_text()
    # OpenSees ends with exit code 0 after a Tcl error; Femora's analyses print an ERROR line first.
    if completed.returncode != 0 or "FEMORA_PROGRESS|ERROR" in text:
        tail = text.splitlines()[-15:]
        raise RuntimeError(f"{command[0]} failed with exit code {completed.returncode}:\n" + "\n".join(tail))


def run_both(runs: Backends, opensees: Optional[str] = None, femorax: Optional[str] = None,
             backends: tuple = ("opensees", "femorax")) -> dict:
    """Run OpenSees and FemoraX on the case's two files when they are configured.

    Args:
        runs: The case's run folders, from ``export_both``.
        opensees: OpenSees executable; ``FEMORA_OPENSEES`` when None.
        femorax: FemoraX executable; ``FEMORA_FEMORAX`` when None.
        backends: The programs to run, of ``"opensees"`` and ``"femorax"``.

    Returns:
        dict: For each backend, True when it ran now, False when skipped.
    """
    opensees = opensees or os.environ.get("FEMORA_OPENSEES")
    femorax = femorax or os.environ.get("FEMORA_FEMORAX")
    ran = {"opensees": False, "femorax": False}
    if opensees and runs.tcl.exists() and "opensees" in backends:
        _run([opensees, runs.tcl.name], runs.opensees_dir, runs.opensees_dir / "run.log")
        ran["opensees"] = True
    if femorax and "femorax" in backends:
        _run([femorax, "run", runs.model_file.name], runs.femorax_dir, runs.femorax_dir / "run.log")
        ran["femorax"] = True
    return ran


OPENSEES_STYLE = dict(color="#315c6d", linewidth=1.6, label="OpenSees")
FEMORAX_STYLE = dict(color="#b65f3a", linestyle="none", marker="o", markersize=4.5,
                     markerfacecolor="none", markeredgewidth=1.2, label="FemoraX")
FEMORAX_LINE_STYLE = dict(color="#b65f3a", linewidth=1.3, linestyle=(0, (4, 2)), label="FemoraX")
REFERENCE_STYLE = dict(color="#6b6b6b", linewidth=1.0, linestyle=(0, (1.5, 1.5)), label="Closed form")


def save_overlay(path: Path, xlabel: str, ylabel: str, curves: list, title: Optional[str] = None,
                 reference_label: str = "Closed form") -> Path:
    """Save one comparison figure: OpenSees solid, FemoraX dashed (markers for a few points), a reference dotted.

    Args:
        path: Output image file.
        xlabel: Horizontal axis label, with units.
        ylabel: Vertical axis label, with units.
        curves: ``(kind, x, y)`` triples, kind ``"opensees"``, ``"femorax"`` or
            ``"reference"``; a curve whose x is None is left out (a backend not run).
        title: Optional figure title.
        reference_label: Legend label of the reference curve.

    Returns:
        Path: The image file.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    figure, axis = plt.subplots(figsize=(6.4, 4.0), constrained_layout=True)
    for kind, x, y in curves:
        if x is None:
            continue
        if kind == "opensees":
            style = OPENSEES_STYLE
        elif kind == "femorax":
            style = FEMORAX_STYLE if len(x) <= 60 else FEMORAX_LINE_STYLE
        else:
            style = dict(REFERENCE_STYLE, label=reference_label)
        axis.plot(x, y, **style)
    axis.set(xlabel=xlabel, ylabel=ylabel)
    if title:
        axis.set_title(title, loc="left", fontsize=10, color="#333333")
    axis.grid(alpha=0.25, linewidth=0.6)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    axis.legend(frameon=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return path
