# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Verification: frequency-independent (Uniform) damping on two oscillators, OpenSees and FemoraX.

Two cantilevers carry a tip mass each, one tuned to 1 Hz and one to 10 Hz, and
both are damped by ``model.damping.uniform`` at 5 % over 0.5-20 Hz. A short
base pulse sets them vibrating; the damping ratio is read from the decay of
each tip's free vibration. Two fits of the damping filters are compared:

- ``fit="opensees"``: OpenSees' filter weights, in both programs. OpenSees and
  FemoraX then give the same histories to rounding, and the measured damping
  falls below the target towards the top of the band.
- ``fit="femorax"`` (FemoraX's default; OpenSees has only its own fit): the
  weights are fitted so that the measured damping ratio is the target across
  the band.

Both programs run a detailed transient analysis with a tight Newton test
(NormDispIncr 1e-14). The implicit purpose stage's default OpenSees procedure
stops Newton at an absolute energy increment of 1e-8, which these millimetre
motions reach before Newton has converged, and part of the damping force is
lost: that run is reported too.

Run with ``FEMORA_OPENSEES`` and ``FEMORA_FEMORAX`` set to the two executables.
"""

from __future__ import annotations

import math
from pathlib import Path

import femora as fm
import numpy as np

from backends import export_both, run_both


# --8<-- [start:configuration]
LENGTH = 3.0  # m
TIP_MASS = 10.0  # t
FREQUENCIES = {"1hz": 1.0, "10hz": 10.0}  # Hz, the cantilevers' undamped frequencies
POSITIONS = {"1hz": 0.0, "10hz": 5.0}  # m, the cantilevers' x
E = 2.0e8  # kPa
AREA = 0.01  # m^2
RATIO, BAND = 0.05, (0.5, 20.0)
PULSE = 0.05  # s, a half-sine base acceleration of 1 m/s^2
DT, FINAL_TIME = 0.002, 10.0
SAME_FIT_TOLERANCE = 1.0e-9
TARGET_TOLERANCE = 0.05  # FemoraX's fit: the measured ratio within 5 % of the target
OUTPUT_DIR = Path("example_outputs") / "verification" / "uniform_damping"
# --8<-- [end:configuration]


def build_model(fit: str, detailed: bool = True) -> fm.Model:
    """Build the two damped oscillators with the given filter fit.

    Args:
        fit: ``"opensees"`` or ``"femorax"``, the damping filters' fit.
        detailed: True for the detailed transient analysis with a tight
            Newton test, False for the implicit purpose stage.
    """
    # --8<-- [start:model]
    model = fm.Model(model_name="uniform_damping")
    damping = model.damping.uniform(dampingRatio=RATIO, freql=BAND[0], freq2=BAND[1], fit=fit)
    region = model.region.element(user_name="damped", damping=damping)
    transformation = model.transformation.transformation3d(transf_type="Linear", vecxz_x=1.0, vecxz_y=0.0, vecxz_z=0.0)
    for name, frequency in FREQUENCIES.items():
        stiffness = TIP_MASS * (2.0 * math.pi * frequency) ** 2  # the tip's lateral stiffness, 3 E I / L^3
        inertia = stiffness * LENGTH**3 / (3.0 * E)
        section = model.section.beam.elastic(user_name=f"section_{name}", E=E, A=AREA, Iz=inertia, Iy=inertia,
                                             G=E / 2.6, J=2.0 * inertia)
        beam = model.element.beam.disp(ndof=6, section=section, transformation=transformation, numIntgrPts=2)
        x = POSITIONS[name]
        model.meshpart.line.single_line(user_name=name, element=beam, region=region, x0=x, y0=0.0, z0=0.0,
                                        x1=x, y1=0.0, z1=LENGTH, number_of_lines=4)
        model.mass.meshpart.closest_point(name, (x, 0.0, LENGTH), [TIP_MASS] * 3 + [0.0] * 3)
    model.assembler.create_section(list(FREQUENCIES), num_partitions=0, merge_points=True)
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    model.constraint.sp.fix_z(zCoordinate=0.0, dofs=[1, 1, 1, 1, 1, 1], tol=1.0e-9)
    # --8<-- [end:model]

    # --8<-- [start:process]
    pulse_time = np.linspace(0.0, PULSE, 11)
    times = np.r_[pulse_time, FINAL_TIME + 1.0]
    values = np.r_[np.sin(np.pi * pulse_time / PULSE), 0.0]
    series = model.time_series.path(time=times.tolist(), values=values.tolist())
    model.process.add_step(model.pattern.uniform_excitation(dof=1, time_series=series), "A base pulse")
    model.process.add_step(model.recorder.vtkhdf(file_base_name="tips.vtkhdf", resp_types=["disp"], delta_t=DT),
                           "Record the displacements")
    if detailed:
        stage = model.analysis.transient(
            name="free_vibration", constraint_handler=model.analysis.constraint.transformation(),
            numberer=model.analysis.numberer.rcm(), system=model.analysis.system.umfpack(),
            algorithm=model.analysis.algorithm.newton(), test=model.analysis.test.normdispincr(tol=1.0e-14, max_iter=50),
            integrator=model.analysis.integrator.newmark(gamma=0.5, beta=0.25), dt=DT, final_time=FINAL_TIME,
            max_retries=0,
        )
    else:
        stage = model.analysis.dynamic(final_time=FINAL_TIME, scheme="implicit", dt=DT)
    model.process.add_step(stage, "Free vibration")
    # --8<-- [end:process]
    return model


def tip_histories(pattern: Path) -> dict:
    """Return the recorded times and each tip's displacement in x."""
    with fm.results.open(str(pattern)) as results:
        found = {"time": np.asarray(results.times)}
        for name in FREQUENCIES:
            tip = results.nearest_point((POSITIONS[name], 0.0, LENGTH), tolerance=1.0e-6)
            found[name] = np.asarray(results.point_history("displacement", tip, component="x"))
    return found


def measured_damping(time: np.ndarray, displacement: np.ndarray) -> tuple[float, float]:
    """Return the damping ratio and the frequency of a free vibration from its successive peaks."""
    late = time > 2.0 * PULSE
    t, u = time[late], displacement[late]
    peaks = np.flatnonzero((u[1:-1] > u[:-2]) & (u[1:-1] >= u[2:]) & (u[1:-1] > 0.0)) + 1
    peaks = peaks[u[peaks] > 1.0e-3 * u[peaks].max()]
    # A parabola through each peak and its neighbours gives the peak's time and value between samples.
    a, b, c = u[peaks - 1], u[peaks], u[peaks + 1]
    shift = 0.5 * (a - c) / (a - 2.0 * b + c)
    peak_time = t[peaks] + shift * (t[1] - t[0])
    peak_value = b - 0.25 * (a - c) * shift
    slope, _ = np.polyfit(np.arange(len(peaks)), np.log(peak_value), 1)
    period = np.mean(np.diff(peak_time))
    decrement = -slope
    return decrement / math.sqrt(4.0 * math.pi**2 + decrement**2), 1.0 / period


def save_decays(path: Path, name: str, found: dict) -> Path:
    """Plot one oscillator's free vibration: OpenSees' fit in both programs and FemoraX's fit."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from backends import FEMORAX_LINE_STYLE, OPENSEES_STYLE

    figure, axis = plt.subplots(figsize=(6.4, 4.0), constrained_layout=True)
    styles = {("opensees_fit", "opensees"): dict(OPENSEES_STYLE, label="OpenSees, its fit"),
              ("opensees_fit", "femorax"): dict(FEMORAX_LINE_STYLE, label="FemoraX, OpenSees' fit"),
              ("femorax_fit", "femorax"): dict(FEMORAX_LINE_STYLE, color="#7a3e8c", linestyle="-", linewidth=1.0,
                                               label="FemoraX, its own fit")}
    end = 4.0 / FREQUENCIES[name] + 0.2  # four periods
    for key, style in styles.items():
        if key in found:
            history = found[key]
            shown = history["time"] <= end
            axis.plot(history["time"][shown], 1e3 * history[name][shown], **style)
    axis.set(xlabel="Time (s)", ylabel="Tip displacement (mm)")
    axis.set_title(f"{FREQUENCIES[name]:g} Hz oscillator, 5 % over 0.5-20 Hz", loc="left", fontsize=10,
                   color="#333333")
    axis.grid(alpha=0.25, linewidth=0.6)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    axis.legend(frameon=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return path


def main() -> None:
    """Run both fits and compare the measured damping with the target."""
    # --8<-- [start:verify]
    cases = {  # case: (fit, detailed analysis, programs)
        "opensees_fit": ("opensees", True, ("opensees", "femorax")),
        "femorax_fit": ("femorax", True, ("femorax",)),
        "opensees_default_procedure": ("opensees", False, ("opensees",)),
    }
    found = {}
    for case, (fit, detailed, backends) in cases.items():
        runs = export_both(build_model(fit, detailed), OUTPUT_DIR / case, "tips")
        run_both(runs, backends=backends)
        for backend in backends:
            pattern = runs.results(backend, "tips*.vtkhdf")
            if list(pattern.parent.glob(pattern.name)):
                found[case, backend] = tip_histories(pattern)
    failed = False
    for (case, backend), histories in found.items():
        for name, frequency in FREQUENCIES.items():
            ratio, measured = measured_damping(histories["time"], histories[name])
            print(f"  {backend}, {case}, {frequency:g} Hz oscillator: damping {100 * ratio:.3f} % "
                  f"({ratio / RATIO:.3f} of the target), frequency {measured:.3f} Hz")
            failed |= case == "femorax_fit" and abs(ratio / RATIO - 1.0) > TARGET_TOLERANCE
    if ("opensees_fit", "opensees") in found and ("opensees_fit", "femorax") in found:
        a, b = found["opensees_fit", "opensees"], found["opensees_fit", "femorax"]
        for name in FREQUENCIES:
            difference = np.max(np.abs(a[name] - b[name])) / np.max(np.abs(a[name]))
            print(f"  OpenSees' fit, {name}: OpenSees against FemoraX {difference:.1e} of the peak")
            failed |= difference > SAME_FIT_TOLERANCE
    for name in FREQUENCIES:
        save_decays(OUTPUT_DIR / f"decay_{name}.png", name, found)
    if failed:
        raise RuntimeError("Uniform damping: the fits do not give the expected damping")
    # --8<-- [end:verify]


if __name__ == "__main__":
    main()
