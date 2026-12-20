# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Verification: a nonlinear layered soil column under a frequency sweep, OpenSees and FemoraX.

Femora's nonlinear layered column (18 m; dense Ottawa, loose Ottawa and dense
Monterey sands as PressureDependMultiYield materials; 3 % Rayleigh damping) is
built with purpose stages: a gravity stage (elastic balance, the switch to the
sands' own law, a second balance), then 20 s of the base frequency sweep. It is
run three ways:

- the same procedure: a detailed transient analysis given to both programs,
  Newmark with Newton and OpenSees' EnergyIncr test at the record's step;
- the implicit purpose stage, ``dynamic(..., scheme="implicit", dt=0.001)``:
  Newmark with Newton at the same step, but each program with its own Newton
  test and its own recovery of a step that does not converge;
- each program's own default: ``dynamic(final_time)``, OpenSees implicit at the
  record's step, FemoraX explicit at 0.9 of its stable step.

The surface accelerations and the loose sand's stress-strain loops are compared.
Run with ``FEMORA_OPENSEES`` and ``FEMORA_FEMORAX`` set to the two executables.
"""

from __future__ import annotations

from pathlib import Path
import runpy

import femora as fm
import numpy as np


EXAMPLE = Path(__file__).resolve().parents[1] / "site_response" / "nonlinear_layered_soil_column.py"
LOOP_DEPTH = -5.25  # the centre of a loose-sand element
# Once the loose sand yields, its response depends on the Newton test itself: FemoraX alone moves by 1.3e-3 of the peak
# acceleration between EnergyIncr 1e-8 and 1e-10 (neither program converges below about 1e-10 here), so the two programs
# can agree only to that level, not to rounding.
SAME_PROCEDURE_TOLERANCE = 2.0e-3
OUTPUT_DIR = Path("example_outputs") / "verification" / "nonlinear_layered_soil_column"


def responses(pattern: Path, grid: np.ndarray) -> dict:
    """Interpolate the relative surface acceleration and loose sand histories.

    Args:
        pattern: VTKHDF recorder file pattern.
        grid: Common sample times in seconds.

    Returns:
        Time, acceleration, shear stress and shear strain on the common grid.
    """
    with fm.results.open(str(pattern)) as results:
        time = np.asarray(results.times)
        top = results.nearest_point((0.0, 0.0, 0.0), tolerance=1.0e-6)
        acceleration = np.asarray(results.point_history("acceleration", top, component="x"))
        centres = results.mesh(0).cell_centers().points
        cell = int(np.argmin(np.abs(centres[:, 2] - LOOP_DEPTH)))
        stress = np.asarray(results.cell_history("stress3D6", cell))[:, 5]  # sigma_zx (OpenSees order 11 22 33 12 23 31)
        strain = np.asarray(results.cell_history("strain3D6", cell))[:, 5]
    return {key: np.interp(grid, time, value) for key, value in
            (("acceleration", acceleration), ("stress", stress), ("strain", strain))} | {"time": grid}


if __name__ == "__main__":
    from backends import export_both, run_both, save_overlay

    found = {}
    cases = ("same_procedure", "implicit_purpose_stage", "own_defaults")
    for case in cases:
        # The example builds through the recorder. Choose the dynamic stage here.
        column = runpy.run_path(str(EXAMPLE))
        model = column["model"]
        final_time = column["FINAL_TIME"]
        dt = column["RECORD_DT"]
        if case == "same_procedure":
            shake = model.analysis.transient(
                name="shake",
                constraint_handler=model.analysis.constraint.transformation(),
                numberer=model.analysis.numberer.rcm(),
                system=model.analysis.system.umfpack(),
                algorithm=model.analysis.algorithm.newton(),
                test=model.analysis.test.energyincr(tol=1e-8, max_iter=30),
                integrator=model.analysis.integrator.newmark(gamma=0.5, beta=0.25),
                dt=dt, final_time=final_time, max_retries=0,
            )
        elif case == "implicit_purpose_stage":
            shake = model.analysis.dynamic(final_time=final_time, scheme="implicit", dt=dt)
        else:
            shake = model.analysis.dynamic(final_time=final_time)
        model.process.add_step(shake, "Shake the column")
        runs = export_both(model, OUTPUT_DIR / case, "column")
        ran = run_both(runs)

        interval = column["RECORDER_DT"]
        grid = np.arange(interval, final_time - interval, interval)
        for backend in ("opensees", "femorax"):
            pattern = runs.results(backend, "column*.vtkhdf")
            if not any(pattern.parent.glob(pattern.name)):
                if ran[backend]:
                    raise RuntimeError(f"{backend} produced no history")
                continue
            response = responses(pattern, grid)
            if not all(np.isfinite(values).all() for values in response.values()):
                raise RuntimeError(f"Non-finite response from {backend}")
            found[case, backend] = response

    failed = False
    for case in cases:
        runs_found = [b for b in ("opensees", "femorax") if (case, b) in found]
        title = case.replace("_", " ").capitalize()
        save_overlay(OUTPUT_DIR / f"surface_acceleration_{case}.png", "Time (s)", "Surface acceleration (m/s$^2$)",
                     [(b, found[case, b]["time"], found[case, b]["acceleration"]) for b in runs_found], title=title)
        save_overlay(OUTPUT_DIR / f"loose_sand_loop_{case}.png", "Shear strain $\\gamma_{zx}$ (%)",
                     "Shear stress $\\tau_{zx}$ (kPa)",
                     [(b, 100.0 * found[case, b]["strain"], found[case, b]["stress"]) for b in runs_found],
                     title=f"{title}: loose sand at {-LOOP_DEPTH} m")
        if len(runs_found) == 2:
            a, b = found[case, "opensees"], found[case, "femorax"]
            for key in ("acceleration", "stress", "strain"):
                difference = np.max(np.abs(a[key] - b[key])) / np.max(np.abs(a[key]))
                print(f"  {case}: {key}, OpenSees against FemoraX: {difference:.1e} of the peak")
                if case == "same_procedure":
                    failed |= difference > SAME_PROCEDURE_TOLERANCE
    if failed:
        raise RuntimeError("The same procedure gives different responses in OpenSees and FemoraX")
