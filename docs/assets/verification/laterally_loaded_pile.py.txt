# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Verification: a laterally loaded pile with the embedded beam interface, OpenSees and FemoraX.

Femora's laterally loaded pile (a 1 m pile, 11 m long, 1 m of it above the
ground, in a graded box of elastic soil; 1 MN at its head) is tied to the soil
by ``model.interface.beam_solid_interface``. OpenSees enforces that interface
(``EmbeddedBeamInterfaceP``) with a penalty; FemoraX enforces the same
conditions exactly, by eliminating the pile's degrees of freedom. The model is
run by OpenSees at penalties from 1e8 to 1e14 and once by FemoraX. OpenSees
solves the static problem directly (Newton with a sparse direct solver). The
exact tie leaves FemoraX's static solvers too poorly conditioned on this mesh
(its matrix-free Krylov solve and its dynamic relaxation both stall), so
FemoraX reaches the same static state by a damped explicit run to rest: the
head load ramped up over 1 s (a Linear series), held there (``load_const``),
and the motion left to die out under mass-proportional damping on every
element until 3 s. The pile's displacement and bending moment along its length
are compared.

OpenSees gets its static procedure through the stages' ``opensees``
overrides, with the Penalty constraint handler of Femora's pile example. With
the Transformation handler of the default procedure, OpenSees (955ceb0) aborts
in ``wipeAnalysis`` when it frees the interface elements' TransformationFE
objects.

Run with ``FEMORA_OPENSEES`` and ``FEMORA_FEMORAX`` set to the two executables.
"""

from __future__ import annotations

import runpy
from pathlib import Path

import femora as fm
import numpy as np
import pyvista as pv

from backends import FEMORAX_STYLE, OPENSEES_STYLE, export_both, run_both


EXAMPLE = Path(__file__).resolve().parents[1] / "soil_structure_interaction" / "laterally_loaded_pile.py"
PENALTIES = [1.0e8, 1.0e10, 1.0e12, 1.0e14]
CONVERGENCE_TOLERANCE = 2.0e-2  # the stiffest penalty against the exact tie, head displacement
OUTPUT_DIR = Path("example_outputs") / "verification" / "laterally_loaded_pile"


def pile_profiles(pattern: Path) -> dict:
    """Read the last recorded state along the pile.

    Args:
        pattern: VTKHDF recorder file pattern.

    Returns:
        Elevations, lateral displacements and lower-end bending moments.
    """
    with fm.results.open(str(pattern)) as results:
        mesh = results.mesh(0)
        lines = np.flatnonzero(np.asarray(mesh.celltypes) == int(pv.CellType.LINE))
        cells = [mesh.get_cell(int(c)).point_ids for c in lines]
        points = np.unique(np.concatenate(cells))
        z = np.asarray(mesh.points)[points, 2]
        frame = np.asarray(results.readers[0].point_frame("displacement", -1))
        moment = np.array([results.cell_history("force3D", int(c))[-1, 4] for c in lines])  # My at the i end
        z_i = np.array([min(np.asarray(mesh.points)[ids, 2]) for ids in cells])
    if not np.isfinite(frame[points, 0]).all() or not np.isfinite(moment).all():
        raise RuntimeError(f"Non-finite pile response in {pattern}")
    order, element_order = np.argsort(z), np.argsort(z_i)
    return {"z": z[order], "ux": frame[points[order], 0], "z_element": z_i[element_order],
            "moment": moment[element_order]}


def save_profiles(path: Path, exact: dict | None, penalties: dict) -> Path:
    """Plot the displacement and moment profiles, OpenSees at each penalty and FemoraX's exact tie."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    figure, (left, right) = plt.subplots(1, 2, figsize=(8.0, 4.6), sharey=True, constrained_layout=True)
    shades = ["#9fbac4", "#6f95a3", "#466f80", "#1f3e4a"]
    for (penalty, profile), shade in zip(penalties.items(), shades):
        style = dict(OPENSEES_STYLE, color=shade, label=f"OpenSees, penalty {penalty:.0e}")
        left.plot(1e3 * profile["ux"], profile["z"], **style)
        right.plot(1e-3 * np.abs(profile["moment"]), profile["z_element"], **style)
    if exact is not None:
        left.plot(1e3 * exact["ux"], exact["z"], **dict(FEMORAX_STYLE, label="FemoraX, exact"))
        right.plot(1e-3 * np.abs(exact["moment"]), exact["z_element"], **dict(FEMORAX_STYLE, label="FemoraX, exact"))
    left.set(xlabel="Pile displacement (mm)", ylabel="Height (m)")
    right.set(xlabel="Bending moment at the element's lower end (kN m)")
    for axis in (left, right):
        axis.grid(alpha=0.25, linewidth=0.6)
        for side in ("top", "right"):
            axis.spines[side].set_visible(False)
    right.legend(frameon=False, fontsize=8)
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return path


if __name__ == "__main__":
    penalties, exact = {}, None
    for k, penalty in enumerate(PENALTIES):
        # Assemble the gallery example and prepare the load and recorder.
        case = runpy.run_path(str(EXAMPLE))
        model = case["model"]
        case["pile_soil_interface"].penalty_param = penalty

        # --8<-- [start:static]
        static = model.analysis.static(
            name="head_load",
            constraint_handler=model.analysis.constraint.penalty(alpha_s=1e15, alpha_m=1e15),
            numberer=model.analysis.numberer.rcm(),
            system=model.analysis.system.umfpack(),
            algorithm=model.analysis.algorithm.newton(),
            test=model.analysis.test.normdispincr(tol=1e-12, max_iter=10),
            integrator=model.analysis.integrator.loadcontrol(incr=1.0),
            num_steps=1, max_retries=0,
        )
        # --8<-- [end:static]

        # Only the first stage needs a Tcl analysis. The static step applies the full load.
        ramp = model.analysis.dynamic(final_time=case["RAMP_TIME"], scheme="explicit", opensees=[static])
        settle = model.analysis.dynamic(final_time=case["FINAL_TIME"], scheme="explicit", opensees=[])
        hold = model.actions.load_const()

        model.process.add_step(case["lateral_pattern"], "Apply the horizontal head load")
        model.process.add_step(case["recorder"], "Record displacements and member forces")
        model.process.add_step(ramp, "Increase the load to 1 MN")
        model.process.add_step(hold, "Hold the load")
        model.process.add_step(settle, "Let the motion settle")

        runs = export_both(model, OUTPUT_DIR / f"penalty_{penalty:.0e}", "pile")
        ran = run_both(runs, backends=("opensees", "femorax") if k == 0 else ("opensees",))
        for backend, executed in ran.items():
            pattern = runs.results(backend, "pile*.vtkhdf")
            if executed and not any(pattern.parent.glob(pattern.name)):
                raise RuntimeError(f"{backend} produced no pile history")
        pattern = runs.results("opensees", "pile*.vtkhdf")
        if list(pattern.parent.glob(pattern.name)):
            penalties[penalty] = pile_profiles(pattern)
        pattern = runs.results("femorax", "pile*.vtkhdf")
        if k == 0 and list(pattern.parent.glob(pattern.name)):
            exact = pile_profiles(pattern)
    save_profiles(OUTPUT_DIR / "pile_profiles.png", exact, penalties)
    if exact is not None:
        print(f"  FemoraX, exact tie: head {1e3 * exact['ux'][-1]:.3f} mm, "
              f"largest moment {1e-3 * np.max(np.abs(exact['moment'])):.1f} kN m")
    for penalty, profile in penalties.items():
        line = (f"  OpenSees, penalty {penalty:.0e}: head {1e3 * profile['ux'][-1]:.3f} mm, "
                f"largest moment {1e-3 * np.max(np.abs(profile['moment'])):.1f} kN m")
        if exact is not None:
            head = abs(profile["ux"][-1] / exact["ux"][-1] - 1.0)
            moment = np.max(np.abs(profile["moment"] - exact["moment"])) / np.max(np.abs(exact["moment"]))
            line += f"; against FemoraX: head {head:.1e}, moment profile {moment:.1e} of the peak"
        print(line)
    if exact is not None and PENALTIES[-1] in penalties:
        stiffest = penalties[PENALTIES[-1]]
        if abs(stiffest["ux"][-1] / exact["ux"][-1] - 1.0) > CONVERGENCE_TOLERANCE:
            raise RuntimeError("OpenSees' stiffest penalty does not approach FemoraX's exact tie")
