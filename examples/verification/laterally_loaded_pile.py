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

import math
from pathlib import Path

import femora as fm
import numpy as np
import pyvista as pv

from backends import FEMORAX_STYLE, OPENSEES_STYLE, export_both, run_both


# --8<-- [start:configuration]
SOIL_BOUNDS = (-8.0, 8.0, -8.0, 8.0, -10.0, 0.0)
SOIL_DIVISIONS = (8, 8, 10)
GRADING_RATIO = 0.8
PILE_BOTTOM = (0.0, 0.0, -10.0)
PILE_HEAD = (0.0, 0.0, 1.0)
PILE_DIAMETER = 1.0
PILE_ELEMENTS = 20
HEAD_LOAD = 1.0e6  # N
PILE_DENSITY = 2500.0  # kg/m^3; the mass matters to FemoraX's run to rest only
RAMP_TIME, SETTLE_TIME = 1.0, 3.0  # s
ALPHA_M = 40.0  # 1/s, mass-proportional damping of the run to rest
PENALTIES = [1.0e8, 1.0e10, 1.0e12, 1.0e14]
CONVERGENCE_TOLERANCE = 2.0e-2  # the stiffest penalty against the exact tie, head displacement
OUTPUT_DIR = Path("example_outputs") / "verification" / "laterally_loaded_pile"
# --8<-- [end:configuration]


def build_model(penalty: float) -> fm.Model:
    """Build Femora's laterally loaded pile with the given interface penalty."""
    # --8<-- [start:model]
    model = fm.Model(model_name="laterally_loaded_pile")
    region = model.region.element(user_name="damped", damping=model.damping.rayleigh(alphaM=ALPHA_M))
    soil = model.material.nd.elastic_isotropic(user_name="elastic_soil", E=2.0e8, nu=0.4, rho=2100.0)
    brick = model.element.brick.std(ndof=3, material=soil, lumped=True)  # lumped: FemoraX runs explicit
    x0, x1, y0, y1, z0, z1 = SOIL_BOUNDS
    nx, ny, nz = SOIL_DIVISIONS
    r = GRADING_RATIO
    blocks = [("soil_sw", x0, 0.0, y0, 0.0, r, r), ("soil_se", 0.0, x1, y0, 0.0, 1 / r, r),
              ("soil_nw", x0, 0.0, 0.0, y1, r, 1 / r), ("soil_ne", 0.0, x1, 0.0, y1, 1 / r, 1 / r)]
    for name, bx0, bx1, by0, by1, rx, ry in blocks:
        model.meshpart.volume.geometric_rectangular_grid(
            user_name=name, element=brick, x_min=bx0, x_max=bx1, y_min=by0, y_max=by1, z_min=z0, z_max=z1,
            nx=nx, ny=ny, nz=nz, x_ratio=rx, y_ratio=ry, z_ratio=r, region=region,
        )
    E, nu, d = 1.0e10, 0.3, PILE_DIAMETER
    section = model.section.beam.elastic(
        user_name="pile_section", E=E, A=math.pi * d**2 / 4, Iz=math.pi * d**4 / 64, Iy=math.pi * d**4 / 64,
        G=E / (2 * (1 + nu)), J=math.pi * d**4 / 32,
    )
    transformation = model.transformation.transformation3d(transf_type="PDelta", vecxz_x=-1.0, vecxz_y=0.0, vecxz_z=0.0)
    pile = model.element.beam.disp(ndof=6, section=section, transformation=transformation, numIntgrPts=5,
                                   massDens=PILE_DENSITY * math.pi * d**2 / 4)
    model.meshpart.line.single_line(
        user_name="pile", element=pile, region=region, x0=PILE_BOTTOM[0], y0=PILE_BOTTOM[1], z0=PILE_BOTTOM[2],
        x1=PILE_HEAD[0], y1=PILE_HEAD[1], z1=PILE_HEAD[2], number_of_lines=PILE_ELEMENTS,
    )
    model.interface.beam_solid_interface(
        name="pile_soil_interface", beam_part="pile", solid_parts=[b[0] for b in blocks], radius=d / 2,
        n_peri=8, n_long=4, penalty_param=penalty, g_penalty=True,
    )
    model.assembler.create_section(meshparts=[b[0] for b in blocks], num_partitions=0, merge_points=True,
                                   tolerance=5.0e-2)
    model.assembler.create_section(meshparts=["pile"], num_partitions=0, merge_points=False)
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    for fix in ("x_min", "x_max", "y_min", "y_max", "z_min"):
        getattr(model.constraint.sp, f"fix_macro_{fix}")(dofs=[1, 1, 1], tol=1.0e-6)
    head = model.mask.nodes.near_point(point=PILE_HEAD, radius=1.0e-4)
    # --8<-- [end:model]

    # --8<-- [start:process]
    load = model.pattern.plain(time_series=model.time_series.linear(factor=1.0 / RAMP_TIME))
    load.add_load.node(node_mask=head, values=[HEAD_LOAD, 0.0, 0.0, 0.0, 0.0, 0.0])
    recorder = model.recorder.vtkhdf(file_base_name="pile.vtkhdf", resp_types=["disp", "force3D"], delta_t=0.5)
    model.process.add_step(load, "The head load")
    model.process.add_step(recorder, "Record the displacements and the member forces")
    opensees = model.analysis.static(
        name="head_load", constraint_handler=model.analysis.constraint.penalty(alpha_s=1.0e15, alpha_m=1.0e15),
        numberer=model.analysis.numberer.rcm(), system=model.analysis.system.umfpack(),
        algorithm=model.analysis.algorithm.newton(), test=model.analysis.test.normdispincr(tol=1.0e-12, max_iter=10),
        integrator=model.analysis.integrator.loadcontrol(incr=1.0), num_steps=1, max_retries=0,
    )
    # OpenSees solves the static problem in the first stage and has nothing to do in the second.
    ramp = model.analysis.dynamic(final_time=RAMP_TIME, scheme="explicit", opensees=[opensees])
    settle = model.analysis.dynamic(final_time=SETTLE_TIME, scheme="explicit", opensees=[])
    model.process.add_step(ramp, "Apply it")
    model.process.add_step(model.actions.load_const(), "Hold it")
    model.process.add_step(settle, "Let the motion die out")
    # --8<-- [end:process]
    return model


def pile_profiles(pattern: Path) -> dict:
    """Return the pile nodes' heights and x displacements, and each element's i-end height and bending moment."""
    with fm.results.open(str(pattern)) as results:
        mesh = results.mesh(0)
        lines = np.flatnonzero(np.asarray(mesh.celltypes) == int(pv.CellType.LINE))
        cells = [mesh.get_cell(int(c)).point_ids for c in lines]
        points = np.unique(np.concatenate(cells))
        z = np.asarray(mesh.points)[points, 2]
        frame = np.asarray(results.readers[0].point_frame("displacement", -1))
        moment = np.array([results.cell_history("force3D", int(c))[-1, 4] for c in lines])  # My at the i end
        z_i = np.array([min(np.asarray(mesh.points)[ids, 2]) for ids in cells])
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


def main() -> None:
    """Run OpenSees at each penalty and FemoraX once, and compare the pile's profiles."""
    # --8<-- [start:verify]
    penalties, exact = {}, None
    for k, penalty in enumerate(PENALTIES):
        runs = export_both(build_model(penalty), OUTPUT_DIR / f"penalty_{penalty:.0e}", "pile")
        run_both(runs, backends=("opensees", "femorax") if k == 0 else ("opensees",))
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
    # --8<-- [end:verify]


if __name__ == "__main__":
    main()
