# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Verification: an elastic cantilever under a tip load, OpenSees and FemoraX.

One Femora model of a cantilever of four displacement-based beam elements with
an elastic section and a transverse tip load, applied in ten equal steps by a
static purpose stage, is written for OpenSees and for FemoraX. Both tip
displacements are compared with the Euler-Bernoulli solution
``P L^3 / (3 E I)`` at every step: the element's cubic displacement field is
exact for end loads in both programs.

Run with ``FEMORA_OPENSEES`` and ``FEMORA_FEMORAX`` set to the two executables.
"""

from __future__ import annotations

from pathlib import Path

import femora as fm
import numpy as np

from backends import export_both, run_both, save_overlay


# --8<-- [start:configuration]
LENGTH = 4.0
TIP_LOAD = -1_000.0
ELASTIC_MODULUS = 200.0e9
AREA = 0.04
SECOND_MOMENT = 1.333333333e-4
SHEAR_MODULUS = 76.923e9
TORSIONAL_CONSTANT = 2.25e-4
STEPS = 10
TOLERANCE = 1.0e-9

OUTPUT_DIR = Path("example_outputs") / "verification" / "elastic_cantilever"
# --8<-- [end:configuration]


def build_model() -> fm.Model:
    """Build the cantilever with a VTKHDF recorder and a static purpose stage."""
    # --8<-- [start:model]
    model = fm.Model(model_name="elastic_cantilever")
    section = model.section.beam.elastic(
        user_name="cantilever_section", E=ELASTIC_MODULUS, A=AREA, Iz=SECOND_MOMENT,
        Iy=SECOND_MOMENT, G=SHEAR_MODULUS, J=TORSIONAL_CONSTANT,
    )
    transformation = model.transformation.transformation3d(
        transf_type="Linear", vecxz_x=0.0, vecxz_y=0.0, vecxz_z=1.0,
    )
    beam = model.element.beam.disp(ndof=6, section=section, transformation=transformation, numIntgrPts=2)
    model.meshpart.line.single_line(
        user_name="cantilever", element=beam, x0=0.0, y0=0.0, z0=0.0,
        x1=LENGTH, y1=0.0, z1=0.0, number_of_lines=4,
    )
    model.assembler.create_section(["cantilever"], num_partitions=0, merge_points=True)
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    model.constraint.sp.fix_x(xCoordinate=0.0, dofs=[1, 1, 1, 1, 1, 1], tol=1.0e-9)
    tip = model.mask.nodes.near_point(point=(LENGTH, 0.0, 0.0), radius=1.0e-9)
    # --8<-- [end:model]

    # --8<-- [start:process]
    load = model.pattern.plain(time_series=model.time_series.linear(factor=1.0))
    load.add_load.node(node_mask=tip, values=[0.0, 0.0, TIP_LOAD, 0.0, 0.0, 0.0])
    recorder = model.recorder.vtkhdf(file_base_name="cantilever.vtkhdf", resp_types=["disp"])
    model.process.add_step(load, "The tip load")
    model.process.add_step(recorder, "Record the displacements")
    model.process.add_step(model.analysis.static(steps=STEPS), "Apply the load in equal steps")
    # --8<-- [end:process]
    return model


def tip_history(pattern: Path) -> tuple[np.ndarray, np.ndarray]:
    """Read the tip's vertical displacement at every recorded step."""
    with fm.results.open(str(pattern)) as results:
        tip = results.nearest_point((LENGTH, 0.0, 0.0), tolerance=1.0e-6)
        return np.asarray(results.times), np.asarray(results.point_history("displacement", tip, component="z"))


def main() -> None:
    """Export, run both solvers when configured, and verify the tip displacement."""
    # --8<-- [start:verify]
    model = build_model()
    runs = export_both(model, OUTPUT_DIR, "elastic_cantilever")
    run_both(runs)
    exact = TIP_LOAD * LENGTH**3 / (3.0 * ELASTIC_MODULUS * SECOND_MOMENT)
    failed = False
    curves = []
    for backend in ("opensees", "femorax"):
        pattern = runs.results(backend, "cantilever*.vtkhdf")
        if not list(pattern.parent.glob(pattern.name)):
            print(f"  {backend:8s}: not run")
            continue
        time, tip = tip_history(pattern)
        error = np.max(np.abs(tip - exact * time)) / abs(exact)
        failed |= error > TOLERANCE
        print(f"  {backend:8s}: tip {tip[-1]:.12e} m, P L^3 / (3 E I) {exact:.12e} m, error {error:.1e}")
        curves.append((backend, -1.0e3 * tip, -TIP_LOAD * time / 1.0e3))
    factor = np.linspace(0.0, 1.0, 11)
    curves.append(("reference", -1.0e3 * exact * factor, -TIP_LOAD * factor / 1.0e3))
    save_overlay(OUTPUT_DIR / "elastic_cantilever.png", "Tip deflection (mm)", "Tip load (kN)", curves)
    if failed:
        raise RuntimeError("The cantilever's tip displacement differs from P L^3 / (3 E I)")
    # --8<-- [end:verify]


if __name__ == "__main__":
    main()
