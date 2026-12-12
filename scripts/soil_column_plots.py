"""Publish the reduced amplification curve for the layered elastic column."""

from pathlib import Path

import runpy

import numpy as np

from _publish_plots import publish


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/site_response/layered_elastic_soil_column.py"
DATA = ROOT / "website/docs/assets/examples/layered-elastic-soil-column/results.json"


def sweep_plot(times, acceleration, stride, ticks):
    """Reduce the sweep while keeping each block's extrema in time order.

    Args:
        times: Input record times in seconds.
        acceleration: Base acceleration in units of g.
        stride: Number of original samples in a block.
        ticks: Time axis limits and tick positions.

    Returns:
        A reduced line plot for the requested interval.
    """
    band = np.flatnonzero((times >= ticks[0]) & (times <= ticks[-1] + 1e-9))
    selected = {band[0], band[-1]}
    for start in range(0, len(band), stride):
        block = band[start:start + stride]
        selected.add(block[np.argmax(acceleration[block])])
        selected.add(block[np.argmin(acceleration[block])])
    points = [[round(float(times[i]), 3), round(float(acceleration[i]), 4)] for i in sorted(selected)]
    return {
        "x": "Time (s)", "y": "Acceleration (g)",
        "xTicks": ticks, "yTicks": [-0.3, -0.15, 0, 0.15, 0.3],
        "series": [{"label": "Base motion", "kind": "line", "points": points}],
    }


def plot_data(case):
    """Keep local extrema and the ends of the frequency band.

    Args:
        case: Globals from a completed column run.

    Returns:
        A line plot with the maxima and minima of successive frequency bins.
    """
    f = case["frequency"]
    amplitude = case["amplification"]
    if not np.isfinite(amplitude).all() or not np.all(np.diff(case["times"]) > 0):
        raise ValueError("Expected finite amplification and increasing recorder times")
    if case["model"].assembled_mesh.n_cells != 25:
        raise ValueError("Expected 25 elements in the layered column")
    with case["results"]["site_response"].open() as fields:
        if not len(fields.times):
            raise ValueError("No deformation records")
    peak = np.argmax(amplitude)
    np.testing.assert_allclose(f[peak], 3.52, atol=0.01)
    np.testing.assert_allclose(amplitude[peak], 26.6, atol=0.05)
    band = np.flatnonzero(f <= 22)
    selected = {band[0], band[-1]}
    for start in range(0, len(band), 8):
        block = band[start:start + 8]
        selected.add(block[np.argmax(amplitude[block])])
        selected.add(block[np.argmin(amplitude[block])])
    points = [[round(float(f[i]), 2), round(float(amplitude[i]), 2)] for i in sorted(selected)]
    transfer = {
        "x": "Frequency (Hz)", "y": "Surface / base amplitude",
        "xTicks": [0, 5, 10, 15, 20, 22], "yTicks": [0, 5, 10, 15, 20, 25, 30],
        "series": [{"label": "Femora", "kind": "line", "points": points}],
    }
    # Use the verification calculation without starting either solver again.
    verification = runpy.run_path(str(ROOT / "examples/verification" / SOURCE.name))
    freq, theory = verification["analytical_transfer_function"](
        case["LAYERS"], case["DAMPING"], case["GRAVITY"],
    )
    analytical = [[round(float(x), 3), round(float(y), 3)] for x, y in zip(freq, theory) if x <= 22]
    # Published OpenSees peak pairs from the TACC run. Do not interpolate between them.
    peaks = [[3.52, 26.6], [9.06, 12.0], [15.58, 5.38], [20.72, 3.13]]
    comparison = {
        **transfer,
        "series": [
            {"label": "FemoraX", "kind": "line", "points": points},
            {"label": "Analytical", "kind": "line", "points": analytical},
            {"label": "OpenSees peaks", "kind": "scatter", "points": peaks},
        ],
    }
    times = case["base_time"]
    acceleration = case["base_acceleration"] / case["GRAVITY"]
    return {
        "transfer": transfer,
        "comparison": comparison,
        "sweep": sweep_plot(times, acceleration, 32, [0, 10, 20, 30, 40, 50]),
        "detail": sweep_plot(times, acceleration, 20, [3, 6, 9, 12]),
    }


if __name__ == "__main__":
    publish(SOURCE, DATA, plot_data, extra_files={
        "sweep.json": ["sweep", "detail"], "comparison.json": ["comparison"],
    })
