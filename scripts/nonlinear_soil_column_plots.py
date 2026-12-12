"""Publish reduced histories for the nonlinear layered column."""

from pathlib import Path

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
    return {
        "surface": history(time, case["relative"], "Time (s)", "Relative acceleration (m/s²)",
                           [0, 5, 10, 15, 20], [-10, -5, 0, 5, 10]),
        "loop": history(case["strain_percent"], case["stress"], "Shear strain (%)",
                        "Shear stress (kPa)", [-0.5, -0.3, -0.1, 0, 0.1, 0.3], [-60, -30, 0, 30, 60]),
    }


if __name__ == "__main__":
    publish(SOURCE, DATA, plot_data)
