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

import femora as fm
import numpy as np
from femora.utils.paths import motions_dir

from backends import export_both, run_both, save_overlay


# --8<-- [start:configuration]
COLUMN_WIDTH = 1.0
COLUMN_DEPTH = 18.0
GRAVITY = 9.81
RECORD_DT = 0.001
FINAL_TIME = 20.0
RECORDER_DT = 0.002
DAMPING = dict(f1=2.76, f2=13.84, damping_factor=0.03)
SOILS = {  # G (Pa), unit weight (kN/m^3), friction and phase-transformation angles, contraction, dilation, liquefaction, e
    "dense_ottawa": (145.0e6, 19.9, 40.0, 27.0, 0.03, (0.8, 5.0), (0.0, 0.0, 0.0), 0.45),
    "loose_ottawa": (75.0e6, 19.1, 29.0, 29.0, 0.21, (0.0, 0.0), (10.0, 0.02, 1.0), 0.85),
    "dense_monterey": (42.0e6, 19.8, 40.0, 27.0, 0.03, (0.8, 5.0), (0.0, 0.0, 0.0), 0.45),
}
LAYERS = [  # from the base up: name, soil, thickness, element size (m)
    ("dense_ottawa_lower", "dense_ottawa", 2.6, 1.3),
    ("dense_ottawa_middle", "dense_ottawa", 2.4, 1.2),
    ("dense_ottawa_upper", "dense_ottawa", 5.0, 1.0),
    ("loose_ottawa", "loose_ottawa", 6.0, 0.5),
    ("dense_monterey", "dense_monterey", 2.0, 0.5),
]
POISSON = 0.3
LOOP_DEPTH = -5.25  # the centre of a loose-sand element
GRAVITY_TOLERANCE = 1.0e-9
# Once the loose sand yields, its response depends on the Newton test itself: FemoraX alone moves by 1.3e-3 of the peak
# acceleration between EnergyIncr 1e-8 and 1e-10 (neither program converges below about 1e-10 here), so the two programs
# can agree only to that level, not to rounding.
SAME_PROCEDURE_TOLERANCE = 2.0e-3
OUTPUT_DIR = Path("example_outputs") / "verification" / "nonlinear_layered_soil_column"
# --8<-- [end:configuration]


def build_model(dynamic: dict | None) -> fm.Model:
    """Build the column with a gravity stage and a dynamic stage.

    Args:
        dynamic: The purpose stage's arguments, or None for the detailed
            transient analysis that both programs run the same way.
    """
    # --8<-- [start:model]
    model = fm.Model(model_name="nonlinear_layered_soil_column")
    region = model.region.element(
        user_name="soil", damping=model.damping.frequency_rayleigh(user_name="soil_damping", **DAMPING),
    )
    elements = {}
    for soil, (g, unit_weight, phi, pt, contraction, dilation, liquefaction, e) in SOILS.items():
        density = unit_weight / GRAVITY  # t/m^3 in kN, m, s
        material = model.material.nd.pressure_depend_multi_yield(
            user_name=soil, nd=3, rho=density, refShearModul=g / 1.0e3,
            refBulkModul=2.0 * g * (1.0 + POISSON) / (3.0 * (1.0 - 2.0 * POISSON)) / 1.0e3,
            frictionAng=phi, peakShearStra=0.1, refPress=80.0, pressDependCoe=0.5, PTAng=pt,
            contrac=contraction, dilat1=dilation[0], dilat2=dilation[1], liquefac1=liquefaction[0],
            liquefac2=liquefaction[1], liquefac3=liquefaction[2], noYieldSurf=20, e=e,
        )
        elements[soil] = model.element.brick.ssp(ndof=3, material=material, b3=-GRAVITY * density)
    z = -COLUMN_DEPTH
    for name, soil, thickness, size in LAYERS:
        model.meshpart.volume.uniform_rectangular_grid(
            user_name=name, element=elements[soil], region=region, x_min=0.0, x_max=COLUMN_WIDTH,
            y_min=0.0, y_max=COLUMN_WIDTH, z_min=z, z_max=z + thickness, nx=1, ny=1, nz=round(thickness / size),
        )
        z += thickness
    model.assembler.create_section(meshparts=[layer[0] for layer in LAYERS], num_partitions=0, merge_points=True)
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    model.constraint.mp.laminar_boundary(bounds=(-COLUMN_DEPTH + 0.1, 0.0), dofs=[1, 2, 3], direction=3)
    model.constraint.sp.fix_macro_z_min(dofs=[1, 1, 1], tol=1.0e-6)
    # --8<-- [end:model]

    # --8<-- [start:process]
    sweep = model.time_series.path(
        filePath=(motions_dir() / "FrequencySweep.acc").as_posix(),
        fileTime=(motions_dir() / "FrequencySweep.time").as_posix(),
        factor=GRAVITY,
    )
    recorder = model.recorder.vtkhdf(
        file_base_name="column.vtkhdf", resp_types=["accel", "stress3D6", "strain3D6"], delta_t=RECORDER_DT,
    )
    model.process.add_step(model.analysis.gravity(tolerance=GRAVITY_TOLERANCE), "The column at rest, then plastic")
    model.process.add_step(model.pattern.uniform_excitation(dof=1, time_series=sweep), "The base sweep")
    model.process.add_step(recorder, "Record accelerations, stresses and strains")
    if dynamic is None:
        shake = model.analysis.transient(
            name="shake", constraint_handler=model.analysis.constraint.transformation(),
            numberer=model.analysis.numberer.rcm(), system=model.analysis.system.umfpack(),
            algorithm=model.analysis.algorithm.newton(), test=model.analysis.test.energyincr(tol=1.0e-8, max_iter=30),
            integrator=model.analysis.integrator.newmark(gamma=0.5, beta=0.25), dt=RECORD_DT,
            final_time=FINAL_TIME, max_retries=0,
        )
    else:
        shake = model.analysis.dynamic(final_time=FINAL_TIME, **dynamic)
    model.process.add_step(shake, "Shake")
    # --8<-- [end:process]
    return model


def responses(pattern: Path) -> dict:
    """Return the surface acceleration and the loose sand's shear stress and strain on a uniform grid."""
    with fm.results.open(str(pattern)) as results:
        time = np.asarray(results.times)
        top = results.nearest_point((0.0, 0.0, 0.0), tolerance=1.0e-6)
        acceleration = np.asarray(results.point_history("acceleration", top, component="x"))
        centres = results.mesh(0).cell_centers().points
        cell = int(np.argmin(np.abs(centres[:, 2] - LOOP_DEPTH)))
        stress = np.asarray(results.cell_history("stress3D6", cell))[:, 5]  # sigma_zx (OpenSees order 11 22 33 12 23 31)
        strain = np.asarray(results.cell_history("strain3D6", cell))[:, 5]
    grid = np.arange(RECORDER_DT, FINAL_TIME - RECORDER_DT, RECORDER_DT)
    return {key: np.interp(grid, time, value) for key, value in
            (("acceleration", acceleration), ("stress", stress), ("strain", strain))} | {"time": grid}


def main() -> None:
    """Run both procedures and compare the surface accelerations and the stress-strain loops."""
    # --8<-- [start:verify]
    cases = {"same_procedure": None, "implicit_purpose_stage": dict(scheme="implicit", dt=RECORD_DT),
             "own_defaults": dict()}
    found = {}
    for case, dynamic in cases.items():
        runs = export_both(build_model(dynamic), OUTPUT_DIR / case, "column")
        run_both(runs)
        for backend in ("opensees", "femorax"):
            pattern = runs.results(backend, "column*.vtkhdf")
            if list(pattern.parent.glob(pattern.name)):
                found[case, backend] = responses(pattern)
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
    # --8<-- [end:verify]


if __name__ == "__main__":
    main()
