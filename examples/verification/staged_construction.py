# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Verification: an elastic fill built in four lifts (FemoraX), against the closed form.

An 8 m column of elastic soil, laterally confined, is built in four lifts of
2 m: the first lift is brought to rest under its weight, then each next lift is
activated (``model.actions.activate``) and the column is brought to rest again
(``model.analysis.gravity``). An activated lift is stress-free in the shape the
column has reached, so a point settles only under the weight placed after it
existed. The settlements and the vertical stresses are compared with the closed
form of staged construction, and the settlements with those of the same column
loaded at once.

OpenSees has no form for activation yet, so FemoraX alone runs this case. Run
with ``FEMORA_FEMORAX`` set to a ``femorax`` executable.
"""

from __future__ import annotations

from pathlib import Path

import femora as fm
import numpy as np

from backends import FEMORAX_STYLE, REFERENCE_STYLE, export_both, run_both


# --8<-- [start:configuration]
LIFTS = 4
LIFT_HEIGHT = 2.0  # m
ELEMENTS_PER_LIFT = 4
E = 50.0e3  # kPa
NU = 0.3
DENSITY = 2.0  # t/m^3
GRAVITY = 9.81
UNIT_WEIGHT = DENSITY * GRAVITY  # kN/m^3
CONSTRAINED_MODULUS = E * (1.0 - NU) / ((1.0 + NU) * (1.0 - 2.0 * NU))
TOLERANCE = 1.0e-6
OUTPUT_DIR = Path("example_outputs") / "verification" / "staged_construction"
# --8<-- [end:configuration]


def build_model(staged: bool) -> fm.Model:
    """Build the column, in lifts (staged) or loaded at once."""
    # --8<-- [start:model]
    model = fm.Model(model_name="staged_construction")
    soil = model.material.nd.elastic_isotropic(user_name="fill", E=E, nu=NU, rho=DENSITY)
    brick = model.element.brick.std(ndof=3, material=soil, b3=-UNIT_WEIGHT, lumped=True)
    for k in range(LIFTS):
        model.meshpart.volume.uniform_rectangular_grid(
            user_name=f"lift_{k + 1}", element=brick, region=None, x_min=0.0, x_max=1.0, y_min=0.0,
            y_max=1.0, z_min=k * LIFT_HEIGHT, z_max=(k + 1) * LIFT_HEIGHT, nx=1, ny=1, nz=ELEMENTS_PER_LIFT,
        )
    model.assembler.create_section(meshparts=[f"lift_{k + 1}" for k in range(LIFTS)], num_partitions=0,
                                   merge_points=True)
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    model.constraint.mp.laminar_boundary(bounds=(0.1, LIFTS * LIFT_HEIGHT), dofs=[1, 2, 3], direction=3)
    model.constraint.sp.fix_macro_z_min(dofs=[1, 1, 1], tol=1.0e-6)
    # --8<-- [end:model]

    # --8<-- [start:process]
    recorder = model.recorder.vtkhdf(file_base_name="fill.vtkhdf", resp_types=["disp", "stress3D6"])
    model.process.add_step(recorder, "Record every balanced state")
    model.process.add_step(model.analysis.gravity(plastic=False, tolerance=1.0e-10), "The first lift at rest")
    if staged:
        for k in range(1, LIFTS):
            model.process.add_step(model.actions.activate(meshparts=f"lift_{k + 1}"), f"Place lift {k + 1}")
            model.process.add_step(model.analysis.gravity(plastic=False, tolerance=1.0e-10), "At rest again")
    # --8<-- [end:process]
    return model


def closed_form(z: np.ndarray, staged: bool) -> np.ndarray:
    """Return the settlement at height z (positive down) and the vertical stress there."""
    top = LIFTS * LIFT_HEIGHT
    if not staged:
        return UNIT_WEIGHT * (top * z - z**2 / 2.0) / CONSTRAINED_MODULUS
    settlement = np.zeros_like(z)
    for i, zi in enumerate(z):
        j = max(1, int(np.ceil(zi / LIFT_HEIGHT - 1.0e-12)))  # the lift that brought the point (1-based)
        below, above = (j - 1) * LIFT_HEIGHT, j * LIFT_HEIGHT
        own = UNIT_WEIGHT * (LIFT_HEIGHT * below + above * (zi - below) - (zi**2 - below**2) / 2.0)
        later = (LIFTS - j) * UNIT_WEIGHT * LIFT_HEIGHT * zi
        settlement[i] = (own + later) / CONSTRAINED_MODULUS
    return settlement


def final_state(pattern: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return the heights and settlements of the column's corner line and the cells' heights and sigma_zz."""
    with fm.results.open(str(pattern)) as results:
        mesh = results.mesh(0)
        points = np.asarray(mesh.points)
        line = np.flatnonzero((np.abs(points[:, 0]) < 1e-9) & (np.abs(points[:, 1]) < 1e-9))
        line = line[np.argsort(points[line, 2])]
        z = points[line, 2]
        settlement = np.array([-results.point_history("displacement", results.nearest_point(points[i], tolerance=1e-9),
                                                      component="z")[-1] for i in line])
        centres = np.asarray(mesh.cell_centers().points)[:, 2]
        stress = np.array([results.cell_history("stress3D6", c)[-1, 2] for c in range(mesh.n_cells)])
    return z, settlement, centres, stress


def save_settlements(path: Path, cases: dict) -> Path:
    """Plot FemoraX's settlements of both columns against their closed forms."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    figure, axis = plt.subplots(figsize=(6.4, 4.0), constrained_layout=True)
    for (staged, label, marker) in ((True, "In four lifts", "o"), (False, "At once", "s")):
        if staged not in cases:
            continue
        z, settlement = cases[staged]
        # Each lift's points settle from the moment it is placed, so the staged profile jumps at each lift's base.
        pieces = [np.linspace(k * LIFT_HEIGHT + (1e-9 if k else 0.0), (k + 1) * LIFT_HEIGHT, 41) for k in range(LIFTS)]
        heights = np.concatenate([np.r_[piece, np.nan] for piece in pieces]) if staged else np.linspace(0, LIFTS * LIFT_HEIGHT, 161)
        shown = np.where(np.isnan(heights), np.nan, 1e3 * closed_form(np.nan_to_num(heights), staged))
        axis.plot(shown, heights, **dict(REFERENCE_STYLE, label=f"{label}: closed form"))
        axis.plot(1e3 * settlement, z, **dict(FEMORAX_STYLE, marker=marker, label=f"{label}: FemoraX"))
    axis.set(xlabel="Settlement (mm)", ylabel="Height (m)")
    axis.grid(alpha=0.25, linewidth=0.6)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    axis.legend(frameon=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return path


def main() -> None:
    """Build in lifts and at once, and compare with the closed forms."""
    # --8<-- [start:verify]
    failed = False
    found = {}
    for staged in (True, False):
        case = "in_lifts" if staged else "at_once"
        runs = export_both(build_model(staged), OUTPUT_DIR / case, "fill", opensees=False)
        run_both(runs)
        pattern = runs.results("femorax", "fill*.vtkhdf")
        if not list(pattern.parent.glob(pattern.name)):
            print(f"  {case}: not run")
            continue
        z, settlement, centres, stress = final_state(pattern)
        exact = closed_form(z, staged)
        error = np.max(np.abs(settlement - exact)) / np.max(exact)
        stress_exact = -UNIT_WEIGHT * (LIFTS * LIFT_HEIGHT - centres)
        stress_error = np.max(np.abs(stress - stress_exact)) / np.max(np.abs(stress_exact))
        failed |= error > TOLERANCE
        print(f"  {case}: largest settlement {1e3 * settlement.max():.3f} mm at {z[np.argmax(settlement)]:.2f} m, "
              f"closed form {1e3 * exact.max():.3f} mm; error {error:.1e} of the peak; sigma_zz {stress_error:.1e}")
        found[staged] = (z, settlement)
    save_settlements(OUTPUT_DIR / "settlement.png", found)
    if failed:
        raise RuntimeError("The staged column's settlements differ from the closed form")
    # --8<-- [end:verify]


if __name__ == "__main__":
    main()
