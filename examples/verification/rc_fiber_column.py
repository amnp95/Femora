# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Verification: a reinforced-concrete fiber column under lateral load cycles, OpenSees and FemoraX.

A 3 m cantilever column with a 0.5 m square section (Concrete02 core and cover,
eight Steel01 bars) carries an axial load of 1,000 kN, brought to rest by a
gravity stage, then lateral loads at its top in force-controlled half cycles:
to +50 kN, -50 kN, +110 kN, -110 kN and back to zero, each a static purpose
stage. The column is three force-based beams with PDelta. The concrete cracks
in the first cycle and the bars approach yield in the second, so the loops open.
The top displacement and the base shear are compared at every load step, twice:

- with the purpose stages, each program with its own static procedure:
  OpenSees' default stops Newton at an energy increment of 1e-8, FemoraX at an
  unbalanced force of 1e-8 of the largest applied one;
- with the same procedure: detailed static analyses given to both programs,
  Newton with a NormUnbalance test of 1e-8 kN, the loads held by ``loadConst``.

Run with ``FEMORA_OPENSEES`` and ``FEMORA_FEMORAX`` set to the two executables.
"""

from __future__ import annotations

from pathlib import Path

import femora as fm
import numpy as np

from backends import export_both, run_both, save_overlay


# --8<-- [start:configuration]
HEIGHT = 3.0  # m
ELEMENTS = 3
HALF_WIDTH = 0.25  # m, a 0.5 m square section
COVER = 0.05  # m
BAR_AREA = 4.9e-4  # m^2, a 25 mm bar
AXIAL_LOAD = 1000.0  # kN
LATERAL_LOADS = [0.0, 50.0, -50.0, 110.0, -110.0, 0.0]  # kN, the end of each half cycle
LOAD_INCREMENT = 5.0  # kN per static step
GJ = 1.06e5  # kN m^2, elastic torsion
SAME_PROCEDURE_TOLERANCE = 1.0e-8
OUTPUT_DIR = Path("example_outputs") / "verification" / "rc_fiber_column"
# --8<-- [end:configuration]


def static_stage(model: fm.Model, steps: int, detailed: bool, name: str) -> list:
    """Return the process steps of one static stage of ``steps`` equal load steps.

    Args:
        model: The model the analysis belongs to.
        steps: Number of equal load steps from pseudo-time t to t + 1.
        detailed: True for the detailed analysis both programs run the same way
            (followed by ``loadConst``), False for the static purpose stage.
        name: Unique name of the detailed analysis.
    """
    if not detailed:
        return [model.analysis.static(steps=steps)]
    analysis = model.analysis.static(
        name=name, constraint_handler=model.analysis.constraint.transformation(),
        numberer=model.analysis.numberer.rcm(), system=model.analysis.system.umfpack(),
        algorithm=model.analysis.algorithm.newton(), test=model.analysis.test.normunbalance(tol=1.0e-8, max_iter=50),
        integrator=model.analysis.integrator.loadcontrol(incr=1.0 / steps), num_steps=steps, max_retries=0,
    )
    return [analysis, model.actions.load_const()]


def build_model(detailed: bool) -> fm.Model:
    """Build the column, its gravity stage and the lateral half cycles.

    Args:
        detailed: True for detailed static analyses in both programs, False
            for the purpose stages.
    """
    # --8<-- [start:section]
    model = fm.Model(model_name="rc_fiber_column")
    core = model.material.uniaxial.concrete02(
        user_name="core", fc=-39.0e3, epsc0=-0.004, fcu=-33.0e3, epscu=-0.03, rat=0.1, ft=3.9e3, Ets=0.975e6,
    )
    cover = model.material.uniaxial.concrete02(
        user_name="cover", fc=-30.0e3, epsc0=-0.002, fcu=-6.0e3, epscu=-0.006, rat=0.1, ft=3.0e3, Ets=1.5e6,
    )
    steel = model.material.uniaxial.steel01(user_name="bars", Fy=420.0e3, E0=200.0e6, b=0.01)
    section = model.section.fiber.section(user_name="rc_column", GJ=GJ)
    c, h = HALF_WIDTH - COVER, HALF_WIDTH
    section.add_rectangular_patch(core, 8, 8, -c, -c, c, c)
    section.add_rectangular_patch(cover, 8, 1, -h, c, h, h)
    section.add_rectangular_patch(cover, 8, 1, -h, -h, h, -c)
    section.add_rectangular_patch(cover, 1, 6, -h, -c, -c, c)
    section.add_rectangular_patch(cover, 1, 6, c, -c, h, c)
    section.add_straight_layer(steel, 4, BAR_AREA, -c, c, c, c)
    section.add_straight_layer(steel, 4, BAR_AREA, -c, -c, c, -c)
    # --8<-- [end:section]

    # --8<-- [start:model]
    transformation = model.transformation.transformation3d(
        transf_type="PDelta", vecxz_x=1.0, vecxz_y=0.0, vecxz_z=0.0,
    )
    column = model.element.beam.force(
        ndof=6, section=section, transformation=transformation, numIntgrPts=5, maxIters=30, tol=1.0e-16,
    )
    model.meshpart.line.single_line(
        user_name="column", element=column, x0=0.0, y0=0.0, z0=0.0, x1=0.0, y1=0.0, z1=HEIGHT,
        number_of_lines=ELEMENTS,
    )
    model.assembler.create_section(["column"], num_partitions=0, merge_points=True)
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    model.constraint.sp.fix_z(zCoordinate=0.0, dofs=[1, 1, 1, 1, 1, 1], tol=1.0e-9)
    top = model.mask.nodes.near_point(point=(0.0, 0.0, HEIGHT), radius=1.0e-9)
    # --8<-- [end:model]

    # --8<-- [start:process]
    axial = model.pattern.plain(time_series=model.time_series.linear())
    axial.add_load.node(node_mask=top, values=[0.0, 0.0, -AXIAL_LOAD, 0.0, 0.0, 0.0])
    model.process.add_step(axial, "The axial load")
    if detailed:
        for step in static_stage(model, 10, True, "axial"):
            model.process.add_step(step, "The column at rest under it")
    else:
        model.process.add_step(model.analysis.gravity(tolerance=1.0e-10), "The column at rest under it")
    model.process.add_step(
        model.recorder.vtkhdf(file_base_name="column.vtkhdf", resp_types=["disp", "force3D"]), "Record every step",
    )
    for k, (start, end) in enumerate(zip(LATERAL_LOADS[:-1], LATERAL_LOADS[1:])):
        change = model.pattern.plain(time_series=model.time_series.linear())
        change.add_load.node(node_mask=top, values=[end - start, 0.0, 0.0, 0.0, 0.0, 0.0])
        model.process.add_step(model.actions.set_time(0.0), "Each half cycle from pseudo-time 0")
        model.process.add_step(change, f"The lateral load from {start:g} to {end:g} kN")
        steps = round(abs(end - start) / LOAD_INCREMENT)
        for step in static_stage(model, steps, detailed, f"half_cycle_{k + 1}"):
            model.process.add_step(step, "Apply it in equal steps")
    # --8<-- [end:process]
    return model


def loops(pattern: Path) -> tuple[np.ndarray, np.ndarray]:
    """Return the top displacement in x and the base shear at every recorded step."""
    with fm.results.open(str(pattern)) as results:
        top = results.nearest_point((0.0, 0.0, HEIGHT), tolerance=1.0e-6)
        displacement = np.asarray(results.point_history("displacement", top, component="x"))
        centres = np.asarray(results.mesh(0).cell_centers().points)[:, 2]
        base = int(np.argmin(centres))
        shear = -np.asarray(results.cell_history("force3D", base))[:, 0]  # the end force at the base node, x
    return displacement, shear


def main() -> None:
    """Run both programs and compare the load-displacement loops."""
    # --8<-- [start:verify]
    failed = False
    for case, detailed in (("purpose_stages", False), ("same_procedure", True)):
        runs = export_both(build_model(detailed), OUTPUT_DIR / case, "column")
        run_both(runs)
        found = {}
        for backend in ("opensees", "femorax"):
            pattern = runs.results(backend, "column*.vtkhdf")
            if list(pattern.parent.glob(pattern.name)):
                found[backend] = loops(pattern)
        save_overlay(OUTPUT_DIR / f"rc_fiber_column_{case}.png", "Top displacement (mm)", "Base shear (kN)",
                     [(b, 1.0e3 * u, v) for b, (u, v) in found.items()], title=case.replace("_", " ").capitalize())
        if len(found) == 2:
            (u1, v1), (u2, v2) = found["opensees"], found["femorax"]
            if len(u1) != len(u2):
                raise RuntimeError(f"OpenSees recorded {len(u1)} steps, FemoraX {len(u2)}")
            displacement = np.max(np.abs(u1 - u2)) / np.max(np.abs(u1))
            shear = np.max(np.abs(v1 - v2)) / np.max(np.abs(v1))
            print(f"  {case}: largest top displacement {1e3 * np.max(np.abs(u1)):.3f} mm; OpenSees against FemoraX: "
                  f"displacement {displacement:.1e}, base shear {shear:.1e} of the peak")
            failed |= detailed and max(displacement, shear) > SAME_PROCEDURE_TOLERANCE
    if failed:
        raise RuntimeError("The same procedure gives different loops in OpenSees and FemoraX")
    # --8<-- [end:verify]


if __name__ == "__main__":
    main()
