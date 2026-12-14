"""Publish column histories. Set FEMORA_OPENSEES to refresh the comparison too."""

import os
from pathlib import Path
import subprocess

import femora as fm

import numpy as np

from _publish_plots import publish


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/site_response/nonlinear_layered_soil_column.py"
DATA = ROOT / "website/docs/assets/examples/nonlinear-layered-soil-column/results.json"


def history(x, y, x_label, y_label, x_ticks, y_ticks):
    """Keep turning points on both axes in recorder order.

    Args:
        x: Horizontal coordinates.
        y: Vertical coordinates.
        x_label: Horizontal axis label with units.
        y_label: Vertical axis label with units.
        x_ticks: Horizontal ticks covering the data.
        y_ticks: Vertical ticks covering the data.

    Returns:
        A Femora line plot with a reduced set of samples.
    """
    selected = {0, len(x) - 1}
    for values, ticks in ((x, x_ticks), (y, y_ticks)):
        if not np.all((ticks[0] <= values) & (values <= ticks[-1])):
            raise ValueError("Axis limits do not cover the recorded history")
        for start in range(0, len(values), 12):
            block = values[start:start + 12]
            selected.update((start + np.argmin(block), start + np.argmax(block)))
    points = [[round(float(x[i]), 5), round(float(y[i]), 4)] for i in sorted(selected)]
    return {
        "x": x_label, "y": y_label, "xTicks": x_ticks, "yTicks": y_ticks,
        "series": [{"label": "Femora", "kind": "line", "points": points}],
    }


def plot_data(case):
    """Check the recorder and prepare the example plots.

    Args:
        case: Globals from the completed example.

    Returns:
        Relative acceleration and the loose sand stress–strain path.
    """
    time = case["times"]
    if not np.all(np.diff(time) > 0) or abs(time[-1] - case["FINAL_TIME"]) > 0.003:
        raise ValueError("Incomplete or unordered recorder history")
    np.testing.assert_allclose(case["centers"][case["cell"], 2], -5.25)
    np.testing.assert_allclose(np.max(np.abs(case["relative"])), 9.224, atol=0.005)
    np.testing.assert_allclose(np.max(np.abs(case["strain_percent"])), 0.4963, atol=0.0005)
    plots = {
        "amplification": {
            "x": "Frequency (Hz)", "y": "Surface / base amplitude",
            "series": [spectrum("Femora", case["frequency"], case["amplification"])],
        },
        "surface": history(time, case["relative"], "Time (s)", "Relative acceleration (m/s²)",
                           [0, 5, 10, 15, 20], [-10, -5, 0, 5, 10]),
        "loop": history(case["strain_percent"], case["stress"], "Shear strain (%)",
                        "Shear stress (kPa)", [-0.5, -0.3, -0.1, 0, 0.1, 0.3], [-60, -30, 0, 30, 60]),
    }

    if os.environ.get("FEMORA_OPENSEES"):
        case["model"].export_to_tcl("column.tcl")
        subprocess.run([os.environ["FEMORA_OPENSEES"], "column.tcl"], check=True)
        plots.update(comparison(case))
    return plots


def spectrum(label, frequency, ratio):
    """Keep every frequency bin in the excited band."""
    if not np.isfinite(ratio).all():
        raise ValueError("Non-finite spectral ratio")
    return dict(label=label, kind="line", points=np.column_stack((frequency, ratio)).round(5).tolist())


def comparison(case):
    """Overlay the two default analyses using the same sample times for spectra."""
    with fm.results.open("column0.vtkhdf") as response:
        top = response.nearest_point((0, 0, 0), tolerance=1e-6)
        times = response.times
        relative = response.point_history("acceleration", top, component="x")
        depths = response.mesh().cell_centers().points[:, 2]
        cell = int(np.argmin(abs(depths + 5.25)))
        np.testing.assert_allclose(depths[cell], -5.25)
        strain = 100 * response.cell_history("strain3D6", cell)[:, 5]
        stress = response.cell_history("stress3D6", cell)[:, 5]

    grid = case["time"]
    if times[0] > grid[0] or times[-1] < grid[-1] or not np.all(np.diff(times) > 0):
        raise ValueError("Incomplete OpenSees history")
    absolute = case["base"] + np.interp(grid, times, relative)
    ratio = np.abs(np.fft.rfft(absolute))[case["band"]] / case["base_amplitude"][case["band"]]
    window = (grid >= 6) & (grid <= 7)
    accel = np.interp(grid, case["times"], case["relative"])
    other = np.interp(grid, times, relative)
    print("OpenSees peaks", max(abs(relative)), max(abs(strain)), max(ratio))
    print("Acceleration difference / OpenSees peak", max(abs(accel - other)) / max(abs(other)))

    def line(label, x, y):
        return dict(label=label, kind="line", points=np.column_stack((x, y)).round(5).tolist())

    # Zoom in on a single second so individual reversals are visible.
    fm_window = (case["times"] >= 6) & (case["times"] <= 7)
    os_window = (times >= 6) & (times <= 7)
    return {
        "motion": dict(x="Time (s)", y="Relative acceleration (m/s²)", series=[
            line("Femora", grid[window], accel[window]),
            line("OpenSees", grid[window], other[window]),
        ]),
        "spectra": dict(x="Frequency (Hz)", y="Surface / base amplitude", series=[
            spectrum("Femora", case["frequency"], case["amplification"]),
            spectrum("OpenSees", case["frequency"], ratio),
        ]),
        "loops": dict(x="Shear strain (%)", y="Shear stress (kPa)", series=[
            line("Femora", case["strain_percent"][fm_window], case["stress"][fm_window]),
            line("OpenSees", strain[os_window], stress[os_window]),
        ]),
    }


if __name__ == "__main__":
    extra = {"comparison.json": ["motion", "spectra", "loops"]} if os.environ.get("FEMORA_OPENSEES") else None
    publish(SOURCE, DATA, plot_data, extra_files=extra)
