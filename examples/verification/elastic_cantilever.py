# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Check a cantilever's vertical displacement at each load increment.

Femora runs the model locally. Set FEMORA_OPENSEES for an additional
comparison with an external OpenSees executable.
"""

import os
import runpy
import subprocess
from pathlib import Path

import femora as fm
import numpy as np

from backends import save_overlay

tutorial = Path(__file__).resolve().parents[1] / "tutorials" / "elastic_cantilever.py"
case = runpy.run_path(str(tutorial))
model = case["model"]
results = case["results"]
displacement = case["displacement"]
load_factor = case["load_factor"]
exact = case["exact"]
LENGTH = case["LENGTH"]
TIP_LOAD = case["TIP_LOAD"]
STEPS = case["STEPS"]
TOLERANCE = 1.0e-9

if len(displacement) != STEPS:
    raise RuntimeError("Expected one displacement per load step")
analytical = exact * load_factor
error = np.max(np.abs(displacement - analytical)) / abs(exact)
print(f"  FemoraX maximum relative error {error:.1e}")
if not np.isfinite(error) or error > TOLERANCE:
    raise RuntimeError("The tip displacement differs from P L^3 / (3 E I)")

curves = [("femorax", -1.0e3 * displacement, -TIP_LOAD * load_factor / 1.0e3)]


# Optionally export the same model and run OpenSees separately.
opensees = os.environ.get("FEMORA_OPENSEES")
if opensees:
    folder = results.output_dir / "opensees"
    folder.mkdir()
    tcl_file = folder / "elastic_cantilever.tcl"
    model.export_to_tcl(filename=str(tcl_file), progress_callback=lambda *_: None)
    log = folder / "run.log"
    with log.open("w") as output:
        subprocess.run(
            [opensees, tcl_file.name], cwd=folder, stdout=output,
            stderr=subprocess.STDOUT, check=True,
        )
    if "FEMORA_PROGRESS|ERROR" in log.read_text():
        raise RuntimeError(f"OpenSees failed. See {log}")

    with fm.results.open(str(folder / "cantilever*.vtkhdf")) as reference:
        point = reference.nearest_point((LENGTH, 0.0, 0.0), tolerance=1.0e-6)
        factors = reference.times
        uz = reference.point_history("displacement", point, component="z")

    opensees_error = np.max(np.abs(uz - exact * factors)) / abs(exact)
    print(f"  OpenSees maximum relative error {opensees_error:.1e}")
    if not np.isfinite(opensees_error) or opensees_error > TOLERANCE:
        raise RuntimeError("The OpenSees tip displacement differs from P L^3 / (3 E I)")
    curves.insert(0, ("opensees", -1.0e3 * uz, -TIP_LOAD * factors / 1.0e3))


# Plot downward deflection and load as positive magnitudes in mm and kN.
factor = np.linspace(0.0, 1.0, STEPS + 1)
curves.append(("reference", -1.0e3 * exact * factor, -TIP_LOAD * factor / 1.0e3))
save_overlay(results.output_dir / "elastic_cantilever.png", "Tip deflection (mm)", "Tip load (kN)", curves)
