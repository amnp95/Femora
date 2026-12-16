"""Publish the displacement, shear and bending profiles from the pile example."""

from pathlib import Path

import matplotlib

import numpy as np

from _publish_plots import publish


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/soil_structure_interaction/laterally_loaded_pile.py"
DATA = ROOT / "website/docs/assets/examples/laterally-loaded-pile/results.json"


def profile(values, elevations, label, ticks):
    """Keep all pile samples in order from tip to head.

    Args:
        values: Horizontal coordinates of the profile.
        elevations: Node or lower-end elevations in metres.
        label: Horizontal axis label with units.
        ticks: Horizontal tick locations.

    Returns:
        A line plot for the shared documentation viewer.
    """
    if not np.all(np.diff(elevations) > 0) or not np.all((ticks[0] <= values) & (values <= ticks[-1])):
        raise ValueError("Check pile ordering and axis limits")
    points = [[round(float(x), 5), round(float(z), 2)] for x, z in zip(values, elevations, strict=True)]
    return {
        "x": label, "y": "Elevation (m)",
        "xTicks": ticks, "yTicks": [-10, -8, -6, -4, -2, 0, 1],
        "series": [{"label": "Femora", "kind": "line", "points": points}],
    }


def plot_data(case):
    """Check that the head has stopped moving and prepare both pile profiles.

    Args:
        case: Globals from a completed pile example.

    Returns:
        The nodal displacement, signed shear and bending moment profiles.
    """
    displacement = case["displacement_mm"]
    shear = case["shear_kN"]
    moment = case["moment_kNm"]
    if len(displacement) != 21 or len(shear) != 20 or len(moment) != 20:
        raise ValueError("Expected 21 pile nodes and 20 beam elements")
    with case["results"]["pile"].open() as response:
        head = response.nearest_point(case["PILE_HEAD"], tolerance=1e-6)
        history = response.point_history("displacement", head, component="x")
        np.testing.assert_allclose(history[-2:], displacement[-1] / 1000, atol=1e-9)
    np.testing.assert_allclose(displacement[-1], 7.279, atol=0.001)
    np.testing.assert_allclose(shear[-1], -case["HEAD_LOAD"] / 1000, atol=0.001)
    np.testing.assert_allclose(moment.max(), 950.8, atol=0.05)
    np.testing.assert_allclose(case["beam_elevation"][moment.argmax()], -0.10)
    return {
        "displacement": profile(displacement, case["elevation"], "Lateral displacement (mm)",
                                [-1, 0, 2, 4, 6, 8]),
        "shear": profile(shear, case["beam_elevation"], "Shear force (kN)",
                         [-1200, -900, -600, -300, 0, 300, 600]),
        "moment": profile(moment, case["beam_elevation"], "Bending moment magnitude (kN m)",
                          [0, 200, 400, 600, 800, 1000]),
    }


if __name__ == "__main__":
    matplotlib.use("Agg")
    publish(SOURCE, DATA, plot_data)
