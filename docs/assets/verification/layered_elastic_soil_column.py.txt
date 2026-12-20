# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Compare the layered elastic column with OpenSees and the analytical transfer function.

Set FEMORA_OPENSEES and FEMORA_FEMORAX to the two executables. The first
comparison uses implicit Newmark in both solvers. The second uses each
solver's default time integration.
"""

from __future__ import annotations

from pathlib import Path
import runpy

import femora as fm
import numpy as np
from femora.tools.transferFunction import TransferFunction


EXAMPLE = Path(__file__).resolve().parents[1] / "site_response" / "layered_elastic_soil_column.py"
SAME_PROCEDURE_TOLERANCE = 1.0e-6
OUTPUT_DIR = Path("example_outputs") / "verification" / "layered_elastic_soil_column"


def surface_acceleration(pattern: Path, grid: np.ndarray) -> np.ndarray:
    """Interpolate the relative acceleration at the surface.

    Args:
        pattern: VTKHDF recorder file pattern.
        grid: Common sample times in seconds.

    Returns:
        Relative acceleration along the x axis in m/s².
    """
    with fm.results.open(str(pattern)) as results:
        top = results.nearest_point((0.0, 0.0, 0.0), tolerance=1.0e-6)
        time = np.asarray(results.times)
        acceleration = np.asarray(results.point_history("acceleration", top, component="x"))
    return np.interp(grid, time, acceleration)


def analytical_transfer_function(layers, damping, gravity):
    """Combine adjacent identical soils for the analytical solution.

    Args:
        layers: Mesh layers ordered from the base up.
        damping: Rayleigh target frequencies and damping ratio.
        gravity: Gravitational acceleration in m/s².

    Returns:
        Frequencies in Hz and surface-to-base amplification factors.
    """
    profile = []
    for _name, shear_modulus, unit_weight, thickness, _size in reversed(layers):
        density = unit_weight * 1.0e3 / gravity
        layer = dict(h=thickness, vs=(shear_modulus / density) ** 0.5, rho=density, damping=damping["damping_factor"],
                     damping_type="rayleigh", f1=damping["f1"], f2=damping["f2"])
        if profile and abs(profile[-1]["vs"] - layer["vs"]) < 1.0e-9 and profile[-1]["rho"] == density:
            profile[-1]["h"] += thickness
        else:
            profile.append(layer)
    frequency, tf, _ = TransferFunction(soil_profile=profile, rock=dict(vs=8000.0, rho=2000.0, damping=0.0),
                                        f_max=22.0).compute()
    return np.asarray(frequency), np.abs(np.asarray(tf))


if __name__ == "__main__":
    from backends import export_both, run_both, save_overlay

    # Use a fresh model for each integration scheme. The example stops before
    # its extra field recorder and dynamic stage when loaded with run_path.
    for case in ("same_procedure", "own_defaults"):
        column = runpy.run_path(str(EXAMPLE))
        options = {}
        if case == "same_procedure":
            options = dict(scheme="implicit", dt=column["RECORD_DT"])
        model = column["model"]
        stage = model.analysis.dynamic(final_time=column["FINAL_TIME"], **options)
        model.process.add_step(stage, "Shake")
        runs = export_both(model, OUTPUT_DIR / case, "column")
        ran = run_both(runs)

        dt = column["RECORDER_DT"]
        time = np.arange(0.0, column["FINAL_TIME"] - dt, dt) + dt
        motion = column["motion"]
        base = np.interp(
            time, np.loadtxt(motion / "FrequencySweep.time"),
            np.loadtxt(motion / "FrequencySweep.acc") * column["GRAVITY"],
        )
        frequency = np.fft.rfftfreq(time.size, d=dt)
        input_spectrum = np.fft.rfft(base)
        keep = (np.abs(input_spectrum) > 1e-3 * np.abs(input_spectrum).max()) & (frequency <= 22.0)
        reference_f, analytical = analytical_transfer_function(
            column["LAYERS"], column["DAMPING"], column["GRAVITY"],
        )

        responses = {}
        curves = []
        for backend in ("opensees", "femorax"):
            pattern = runs.results(backend, "column*.vtkhdf")
            if not any(pattern.parent.glob(pattern.name)):
                if ran[backend]:
                    raise RuntimeError(f"{backend} produced no acceleration history")
                continue
            relative = surface_acceleration(pattern, time)
            if not np.isfinite(relative).all():
                raise RuntimeError(f"Non-finite acceleration from {backend}")
            responses[backend] = relative
            surface_spectrum = np.fft.rfft(relative + base)
            amplification = np.abs(surface_spectrum[keep] / input_spectrum[keep])
            curves.append((backend, frequency[keep], amplification))

        curves.append(("reference", reference_f, analytical))
        save_overlay(
            OUTPUT_DIR / f"transfer_function_{case}.png", "Frequency (Hz)", "|Surface / base|",
            curves, title=case.replace("_", " ").capitalize(), reference_label="Analytical",
        )
        if len(responses) == 2:
            reference = responses["opensees"]
            difference = np.max(np.abs(reference - responses["femorax"])) / np.max(np.abs(reference))
            print(f"  {case}: surface acceleration, OpenSees against FemoraX: {difference:.1e} of the peak")
            if case == "same_procedure" and (
                not np.isfinite(difference) or difference > SAME_PROCEDURE_TOLERANCE
            ):
                raise RuntimeError("The same procedure gives different surface accelerations in OpenSees and FemoraX")
