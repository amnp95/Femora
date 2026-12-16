"""Publish the uniform damping tutorial with FEMORA_OPENSEES set."""

import os
from pathlib import Path
import subprocess

import femora as fm
import numpy as np

from _publish_plots import publish

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/tutorials/uniform_damping.py"
DATA = ROOT / "website/docs/assets/tutorials/uniform-damping/results.json"


def plot_data(case):
    """Compare the default analysis with its direct Tcl export.

    Args:
        case: Completed tutorial namespace.

    Returns:
        Tip histories and normalized peak amplitudes for the tutorial.
    """
    case["model"].export_to_tcl("damping.tcl")
    subprocess.run([os.environ["FEMORA_OPENSEES"], "damping.tcl"], check=True)
    decay = dict(x="Cycles after first peak", y="Peak amplitude (%)", series=[],
                 xTicks=[0, 2, 4, 6, 8], yTicks=[0, 25, 50, 75, 100])
    plots = {"decay": decay}
    with fm.results.open("tips0.vtkhdf") as reference:
        for name in ("slow", "fast"):
            frequency = case[f"{name}_frequency"]
            tip = reference.nearest_point(case[f"{name}_tip"], tolerance=1e-6)
            other = reference.point_history("displacement", tip, component="x")
            plot = dict(x="Time (s)", y="Tip displacement (mm)", series=[])
            plots[name] = plot
            for label, times, history in [
                ("Femora", case["time"], case[f"{name}_disp"]),
                ("OpenSees", reference.times, other),
            ]:
                t, u = np.asarray(times), np.asarray(history)
                assert np.isclose(t[-1], case["end_time"]) and np.isfinite(u).all()
                # Retain full sampling for the fast beam and 100 samples per slow cycle.
                stride = 5 if frequency == 1 else 1
                shown = np.flatnonzero(t <= 4 / frequency + 0.2)[::stride]
                points = np.column_stack((t[shown], 1000 * u[shown]))
                plot["series"].append(dict(label=label, kind="line", points=points.round(6).tolist()))

                free = u[t > 2 * case["duration"]]
                peaks = free[1:-1][(free[1:-1] > free[:-2]) & (free[1:-1] >= free[2:])]
                peaks = peaks[peaks > 0.001 * peaks.max()]
                ratio = case["damping_ratio"](free)
                print(f"{label} {frequency:g} Hz: {ratio:.3%}")
                if label == "Femora":
                    assert abs(ratio / 0.05 - 1) <= 0.05
                    values = 100 * peaks[:9] / peaks[0]
                    decay["series"].append(dict(label=f"{frequency:g} Hz", kind="line",
                                                points=list(enumerate(values.round(4).tolist()))))
    return plots


if __name__ == "__main__":
    publish(SOURCE, DATA, plot_data)
