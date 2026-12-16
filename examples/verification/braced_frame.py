# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Verification: a five-storey steel braced frame, OpenSees and FemoraX.

Femora's SteelConcentricallyBracedFrame3D (5 storeys, 3 x 3 bays, force-based
beams with Steel01 fiber sections, truss braces, rigid diaphragms with floor
masses) is built with purpose stages and run three ways:

- an earthquake with the same procedure: ``gravity()``, then the first 10 s of
  the Kobe record by a detailed transient analysis given to both programs
  (Newmark with Newton and the NormDispIncr test of Femora's example);
- the same earthquake by the implicit purpose stage,
  ``dynamic(..., scheme="implicit", dt=0.01)``: Newmark with Newton, each
  program with its own Newton test;
- the same earthquake with each program's own default: ``dynamic(final_time)``,
  OpenSees implicit at the record's step, FemoraX explicit;
- a pushover: ``gravity()``, then lateral loads growing to a base shear of
  4,000 kN in ``static(steps=40)``, the frame yielding.

The roof's displacement is compared. Run with ``FEMORA_OPENSEES`` and
``FEMORA_FEMORAX`` set to the two executables.
"""

from __future__ import annotations

from pathlib import Path

import femora as fm
import numpy as np
from femora.tools.buildings import SteelConcentricallyBracedFrame3D

from backends import export_both, run_both, save_overlay


# --8<-- [start:configuration]
GEOMETRY = dict(
    num_stories=5, x_bays=[8, 8, 8], y_bays=[8, 8, 8], story_heights=[4, 3.5, 3.5, 3.5, 3.5],
    floor_masses=[250, 250, 250, 250, 200], column_sections="W14X90", beam_sections="W18X35",
    brace_sections="HSS8X8X3/8", member_formulation="force_based",
)
YIELD_STRENGTH = 150000.0  # kPa
STEEL_E = 200e6  # kPa
G = 76.923076923e6
DENSITY = 7.85  # t/m^3
RECORD_DT = 0.01
FINAL_TIME = 10.0
ALPHA_M = 2 * 0.02 * 2 * np.pi * 1.8082838126369407  # 2 % at the first mode, mass proportional
BASE_SHEAR = 4000.0  # kN
PUSH_STEPS = 40
ROOF = (0.0, 0.0, 18.0)  # a roof corner
MOTIONS = Path(__file__).resolve().parents[1] / "inputs" / "motions"
GRAVITY_TOLERANCE = 1.0e-9
SAME_PROCEDURE_TOLERANCE = 1.0e-6
OUTPUT_DIR = Path("example_outputs") / "verification" / "braced_frame"
# --8<-- [end:configuration]


def build_model(loading: str, dynamic: dict | None = None) -> fm.Model:
    """Build the frame, its gravity stage and the earthquake or the pushover.

    Args:
        loading: ``"earthquake"`` or ``"pushover"``.
        dynamic: The earthquake's purpose stage arguments, or None for the
            detailed transient analysis that both programs run the same way.
    """
    # --8<-- [start:model]
    model = fm.Model(model_name="braced_frame")
    steel = model.material.uniaxial.steel01(user_name="steel", Fy=YIELD_STRENGTH, E0=STEEL_E, b=0.01)
    building = SteelConcentricallyBracedFrame3D(**GEOMETRY)
    building.build(model=model, material=steel, G=G, material_density=DENSITY)
    model.assembler.create_section(meshparts=[building.name_prefix], num_partitions=1)
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    building.apply_fixed_base(model)
    # Preserve the published comparison, which excluded diaphragm masses from damping.
    building.create_rigid_diaphragms(model, include_masters_in_region=False)
    # --8<-- [end:model]

    # --8<-- [start:process]
    model.process.add_step(building.create_gravity_pattern(model, g=9.81), "The floors' weight")
    model.process.add_step(model.analysis.gravity(tolerance=GRAVITY_TOLERANCE), "The frame at rest under its weight")
    recorder = model.recorder.vtkhdf(file_base_name="frame.vtkhdf", resp_types=["disp"],
                                     delta_t=RECORD_DT if loading == "earthquake" else None)
    if loading == "earthquake":
        time = np.r_[0.0, np.loadtxt(MOTIONS / "kobe.time")]
        acceleration = np.r_[0.0, np.loadtxt(MOTIONS / "kobe.acc")] * 9.81
        series = model.time_series.path(time=time.tolist(), values=acceleration.tolist())
        building.region.damping = model.damping.rayleigh(alphaM=ALPHA_M)
        model.process.add_step(model.pattern.uniform_excitation(dof=1, time_series=series), "Kobe")
        model.process.add_step(recorder, "Record the displacements")
        if dynamic is None:
            shake = model.analysis.transient(
                name="shake", constraint_handler=model.analysis.constraint.transformation(),
                numberer=model.analysis.numberer.rcm(), system=model.analysis.system.umfpack(),
                algorithm=model.analysis.algorithm.newton(),
                test=model.analysis.test.normdispincr(tol=1.0e-8, max_iter=30),
                integrator=model.analysis.integrator.newmark(gamma=0.5, beta=0.25), dt=RECORD_DT,
                final_time=FINAL_TIME, max_retries=0,
            )
        else:
            shake = model.analysis.dynamic(final_time=FINAL_TIME, **dynamic)
        model.process.add_step(shake, "Shake")
    else:
        push = building.create_pushover_pattern(
            model, time_series=model.time_series.linear(), base_shear=BASE_SHEAR, direction="x",
            distribution="mass_height",
        )
        model.process.add_step(push, "Lateral loads to the full base shear at pseudo-time 1")
        model.process.add_step(recorder, "Record the displacements")
        model.process.add_step(model.analysis.static(steps=PUSH_STEPS), "Push")
    # --8<-- [end:process]
    return model


def roof_history(pattern: Path) -> tuple[np.ndarray, np.ndarray]:
    """Return the recorded times and the roof corner's displacement in x."""
    with fm.results.open(str(pattern)) as results:
        roof = results.nearest_point(ROOF, tolerance=1.0e-6)
        return np.asarray(results.times), np.asarray(results.point_history("displacement", roof, component="x"))


def main() -> None:
    """Run the three cases and compare the roof displacements."""
    # --8<-- [start:verify]
    cases = {
        "earthquake_same_procedure": ("earthquake", None),
        "earthquake_implicit_purpose_stage": ("earthquake", dict(scheme="implicit", dt=RECORD_DT)),
        "earthquake_own_defaults": ("earthquake", dict()),
        "pushover": ("pushover", None),
    }
    failed = False
    for case, (loading, dynamic) in cases.items():
        runs = export_both(build_model(loading, dynamic), OUTPUT_DIR / case, "frame")
        run_both(runs)
        found = {}
        for backend in ("opensees", "femorax"):
            pattern = runs.results(backend, "frame*.vtkhdf")
            if list(pattern.parent.glob(pattern.name)):
                found[backend] = roof_history(pattern)
        title = case.replace("_", " ").capitalize()
        if loading == "earthquake":
            curves = [(b, t, 1.0e3 * u) for b, (t, u) in found.items()]
            save_overlay(OUTPUT_DIR / f"{case}.png", "Time (s)", "Roof displacement (mm)", curves, title=title)
        else:
            curves = [(b, 1.0e3 * u, BASE_SHEAR * t) for b, (t, u) in found.items()]
            save_overlay(OUTPUT_DIR / f"{case}.png", "Roof displacement (mm)", "Base shear (kN)", curves, title=title)
        if len(found) == 2:
            (t1, u1), (t2, u2) = found["opensees"], found["femorax"]
            grid = t1[(t1 >= max(t1[0], t2[0])) & (t1 <= min(t1[-1], t2[-1]))]
            a, b = np.interp(grid, t1, u1), np.interp(grid, t2, u2)
            difference = np.max(np.abs(a - b)) / np.max(np.abs(a))
            print(f"  {case}: roof displacement {1e3 * np.max(np.abs(a)):.2f} mm, OpenSees against FemoraX: "
                  f"{difference:.1e} of the peak")
            if case in ("earthquake_same_procedure", "pushover"):
                failed |= difference > SAME_PROCEDURE_TOLERANCE
    if failed:
        raise RuntimeError("The same procedure gives different roof displacements in OpenSees and FemoraX")
    # --8<-- [end:verify]


if __name__ == "__main__":
    main()
