"""Run the cantilever tutorial and refresh or check its reduced plot data."""

import argparse
import json
import os
from pathlib import Path
import runpy
import tempfile

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/tutorials/elastic_cantilever.py"
DATA = ROOT / "website/docs/assets/tutorials/elastic-cantilever/results.json"


def plot_data(case):
    """Compare the recorded displacements with Euler–Bernoulli beam theory.

    Args:
        case: Globals from the completed tutorial.

    Returns:
        Plot specifications containing only the sampled curves and observations.
    """
    length = case["LENGTH"]
    force = case["TIP_LOAD"]
    rigidity = case["ELASTIC_MODULUS"] * case["SECOND_MOMENT"]
    steps = case["STEPS"]
    factors = case["load_factor"]
    tip = case["displacement"]
    exact = force * length**3 / (3 * rigidity)
    tolerance = abs(exact) * 1e-9
    np.testing.assert_allclose(factors, np.arange(1, steps + 1) / steps, atol=1e-12, rtol=0)
    np.testing.assert_allclose(tip, exact * factors, atol=tolerance, rtol=0)

    def deflection(x):
        return force * x**2 * (3 * length - x) / (6 * rigidity)

    positions = np.linspace(0, length, 5)
    with case["results"].open() as recorder:
        observed = []
        for x in positions:
            point = recorder.nearest_point((x, 0.0, 0.0), tolerance=1e-6)
            observed.append(recorder.point_history("displacement", point, component="z")[-1])
    np.testing.assert_allclose(observed, deflection(positions), atol=tolerance, rtol=0)

    def series(label, kind, xs, ys):
        # Round only after validation so platform roundoff does not change the snapshot.
        points = [[round(float(x), 8), round(float(y), 8)] for x, y in zip(xs, ys)]
        return {"label": label, "kind": kind, "points": points}

    x = np.linspace(0, length, 33)
    return {
        "shape": {
            "x": "Distance from support (m)",
            "y": "Vertical displacement (mm)",
            "series": [
                series("Beam theory", "line", x, 1000 * deflection(x)),
                series("Femora", "scatter", positions, 1000 * np.array(observed)),
            ],
        },
        "load": {
            "x": "Downward tip displacement (mm)",
            "y": "Downward load (kN)",
            "series": [
                series("Beam theory", "line", [0, -1000 * exact], [0, -force / 1000]),
                series("Femora", "scatter", -1000 * tip, -force * factors / 1000),
            ],
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if published data is stale")
    args = parser.parse_args()
    # Keep model files and recorder output out of the checkout.
    previous = Path.cwd()
    with tempfile.TemporaryDirectory() as folder:
        try:
            os.chdir(folder)
            plots = plot_data(runpy.run_path(str(SOURCE)))
        finally:
            os.chdir(previous)
    data = json.dumps(plots, allow_nan=False, separators=(",", ":")) + "\n"
    if args.check:
        if not DATA.exists() or DATA.read_text() != data:
            raise SystemExit("Stale plot data. Run python scripts/cantilever_plots.py")
    else:
        DATA.write_text(data)
    print(f"{'Checked' if args.check else 'Updated'} {DATA.name}")


if __name__ == "__main__":
    main()
