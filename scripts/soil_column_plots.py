"""Publish the reduced amplification curve for the layered elastic column."""

from pathlib import Path

import numpy as np

from _publish_plots import publish


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/site_response/layered_elastic_soil_column.py"
DATA = ROOT / "website/docs/assets/examples/layered-elastic-soil-column/results.json"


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
    return {
        "transfer": {
            "x": "Frequency (Hz)", "y": "Surface / base amplitude",
            "xTicks": [0, 5, 10, 15, 20, 22], "yTicks": [0, 5, 10, 15, 20, 25, 30],
            "series": [{"label": "FemoraX", "kind": "line", "points": points}],
        },
    }


if __name__ == "__main__":
    publish(SOURCE, DATA, plot_data)
