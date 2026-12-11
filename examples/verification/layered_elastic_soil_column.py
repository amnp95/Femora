# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Verification: a layered elastic soil column under a frequency sweep, OpenSees and FemoraX.

Femora's layered elastic column (18 m, five layers, 3 % Rayleigh damping between
2.76 and 13.84 Hz) is built once with purpose stages (gravity, then a dynamic
stage under the base sweep) and run twice:

- the same procedure: ``dynamic(..., scheme="implicit", dt=0.001)``, Newmark with
  Newton at the record's step in both programs; the surface accelerations agree
  to the solvers' tolerances;
- each program's own default: ``dynamic(final_time)``, OpenSees implicit at the
  record's step, FemoraX explicit at 0.9 of its stable step; they differ by the
  two schemes' time discretization.

Both are compared with the analytical transfer function of the layered profile.
Run with ``FEMORA_OPENSEES`` and ``FEMORA_FEMORAX`` set to the two executables.
"""

from __future__ import annotations

from pathlib import Path

import femora as fm
import numpy as np
from femora.tools.transferFunction import TransferFunction
from femora.utils.paths import motions_dir

from backends import export_both, run_both, save_overlay


# --8<-- [start:configuration]
COLUMN_WIDTH = 1.0
COLUMN_DEPTH = 18.0
GRAVITY = 9.81
RECORD_DT = 0.001
FINAL_TIME = 50.0
RECORDER_DT = 0.002
DAMPING = dict(f1=2.76, f2=13.84, damping_factor=0.03)
LAYERS = [  # from the base up: shear modulus (Pa), unit weight (kN/m^3), thickness, element size (m)
    ("dense_ottawa_lower", 145.0e6, 19.9, 2.6, 1.3),
    ("dense_ottawa_middle", 145.0e6, 19.9, 2.4, 1.2),
    ("dense_ottawa_upper", 145.0e6, 19.9, 5.0, 1.0),
    ("loose_ottawa", 75.0e6, 19.1, 6.0, 0.5),
    ("dense_monterey", 42.0e6, 19.8, 2.0, 0.5),
]
POISSON = 0.3
SAME_PROCEDURE_TOLERANCE = 1.0e-6
OUTPUT_DIR = Path("example_outputs") / "verification" / "layered_elastic_soil_column"
# --8<-- [end:configuration]


def build_model(dynamic: dict) -> fm.Model:
    """Build the column with a gravity stage and the given dynamic stage's arguments."""
    # --8<-- [start:model]
    model = fm.Model(model_name="layered_elastic_soil_column")
    region = model.region.element(
        user_name="soil", damping=model.damping.frequency_rayleigh(user_name="soil_damping", **DAMPING),
    )
    z = -COLUMN_DEPTH
    for name, shear_modulus, unit_weight, thickness, size in LAYERS:
        density = unit_weight / GRAVITY  # t/m^3 in kN, m, s
        material = model.material.nd.elastic_isotropic(
            user_name=name, E=2.0 * shear_modulus * (1.0 + POISSON) / 1.0e3, nu=POISSON, rho=density,
        )
        element = model.element.brick.ssp(ndof=3, material=material, b3=-GRAVITY * density)
        model.meshpart.volume.uniform_rectangular_grid(
            user_name=name, element=element, region=region, x_min=0.0, x_max=COLUMN_WIDTH,
            y_min=0.0, y_max=COLUMN_WIDTH, z_min=z, z_max=z + thickness, nx=1, ny=1,
            nz=round(thickness / size),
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
        file_base_name="column.vtkhdf", resp_types=["accel"], delta_t=RECORDER_DT,
    )
    model.process.add_step(model.analysis.gravity(), "The column at rest under its weight")
    model.process.add_step(model.pattern.uniform_excitation(dof=1, time_series=sweep), "The base sweep")
    model.process.add_step(recorder, "Record the accelerations")
    model.process.add_step(model.analysis.dynamic(final_time=FINAL_TIME, **dynamic), "Shake")
    # --8<-- [end:process]
    return model


def surface_acceleration(pattern: Path):
    """Return the surface's relative acceleration in x on a uniform grid of RECORDER_DT.

    An explicit run records at its own steps, so each history is interpolated
    onto the same times before the two are compared or transformed.
    """
    with fm.results.open(str(pattern)) as results:
        top = results.nearest_point((0.0, 0.0, 0.0), tolerance=1.0e-6)
        time = np.asarray(results.times)
        acceleration = np.asarray(results.point_history("acceleration", top, component="x"))
    grid = np.arange(0.0, FINAL_TIME - RECORDER_DT, RECORDER_DT) + RECORDER_DT
    return grid, np.interp(grid, time, acceleration)


def transfer_function(time: np.ndarray, relative: np.ndarray):
    """Return the surface-to-base transfer function of a run."""
    base = np.interp(time, np.loadtxt(motions_dir() / "FrequencySweep.time"),
                     np.loadtxt(motions_dir() / "FrequencySweep.acc") * GRAVITY)
    frequency = np.fft.rfftfreq(time.size, d=RECORDER_DT)
    base_spectrum = np.fft.rfft(base)
    surface_spectrum = np.fft.rfft(relative + base)
    keep = np.abs(base_spectrum) > 1.0e-3 * np.abs(base_spectrum).max()
    return frequency[keep], np.abs(surface_spectrum[keep] / base_spectrum[keep])


def analytical_transfer_function():
    """Return the analytical transfer function of the three strata on a stiff base."""
    profile = []
    for _name, shear_modulus, unit_weight, thickness, _size in reversed(LAYERS):
        density = unit_weight * 1.0e3 / GRAVITY
        layer = dict(h=thickness, vs=(shear_modulus / density) ** 0.5, rho=density, damping=0.03,
                     damping_type="rayleigh", f1=DAMPING["f1"], f2=DAMPING["f2"])
        if profile and abs(profile[-1]["vs"] - layer["vs"]) < 1.0e-9 and profile[-1]["rho"] == density:
            profile[-1]["h"] += thickness
        else:
            profile.append(layer)
    frequency, tf, _ = TransferFunction(soil_profile=profile, rock=dict(vs=8000.0, rho=2000.0, damping=0.0),
                                        f_max=22.0).compute()
    return np.asarray(frequency), np.abs(np.asarray(tf))


def main() -> None:
    """Run both procedures, compare the surface responses and the transfer functions."""
    # --8<-- [start:verify]
    cases = {
        "same_procedure": dict(scheme="implicit", dt=RECORD_DT),
        "own_defaults": dict(),
    }
    responses = {}
    for case, dynamic in cases.items():
        runs = export_both(build_model(dynamic), OUTPUT_DIR / case, "column")
        run_both(runs)
        for backend in ("opensees", "femorax"):
            pattern = runs.results(backend, "column*.vtkhdf")
            if list(pattern.parent.glob(pattern.name)):
                responses[case, backend] = surface_acceleration(pattern)
    frequency, analytical = analytical_transfer_function()
    failed = False
    for case in cases:
        curves = []
        for backend in ("opensees", "femorax"):
            if (case, backend) in responses:
                f, tf = transfer_function(*responses[case, backend])
                keep = f <= 22.0
                curves.append((backend, f[keep], tf[keep]))
        curves.append(("reference", frequency, analytical))
        save_overlay(OUTPUT_DIR / f"transfer_function_{case}.png", "Frequency (Hz)", "|Surface / base|", curves,
                     title=case.replace("_", " ").capitalize(), reference_label="Analytical")
        if all((case, b) in responses for b in ("opensees", "femorax")):
            (_, a1), (_, a2) = responses[case, "opensees"], responses[case, "femorax"]
            difference = np.max(np.abs(a1 - a2)) / np.max(np.abs(a1))
            print(f"  {case}: surface acceleration, OpenSees against FemoraX: {difference:.1e} of the peak")
            if case == "same_procedure":
                failed |= difference > SAME_PROCEDURE_TOLERANCE
    if failed:
        raise RuntimeError("The same procedure gives different surface accelerations in OpenSees and FemoraX")
    # --8<-- [end:verify]


if __name__ == "__main__":
    main()
