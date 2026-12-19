"""Publish the dynamic pile example's boundary comparison.

Each boundary takes minutes to run, so this script reduces finished runs
instead of running the example. Run the example once with each ``BOUNDARY``,
then:

    python scripts/dynamic_pile_plots.py example_outputs/dynamic_pile_soil_interaction

Each boundary's newest run below ``fixed``, ``pml`` and ``rayleigh`` is read.
"""

import argparse
import json
from pathlib import Path

import numpy as np

from femora.results.run import load


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "website/docs/assets/examples/dynamic-pile-soil-interaction"
BOUNDARIES = (("fixed", "Fixed"), ("pml", "PML"), ("rayleigh", "Rayleigh"))
FINAL_TIME = 12.0
# Point name, position in metres and the displacement component shown.
POINTS = (
    ("head_x", (0.0, 0.0, 2.0), "x", "Pile head, x displacement (mm)"),
    ("ground_x", (4.0, 0.0, 0.0), "x", "Ground 4 m from the pile, x displacement (mm)"),
    ("ground_z", (4.0, 0.0, 0.0), "z", "Ground 4 m from the pile, z displacement (mm)"),
)


def newest_run(runs, boundary):
    """Return the newest completed run of one boundary.

    Args:
        runs: Folder holding ``fixed``, ``pml`` and ``rayleigh`` as the example writes them.
        boundary: Folder name of the boundary.

    Returns:
        The run's results, loaded from its manifest.
    """
    manifests = sorted((runs / boundary).glob("*/results.json"), key=lambda path: path.stat().st_mtime)
    if not manifests:
        raise FileNotFoundError(f"No completed run for {boundary} in {runs}")
    return load(manifests[-1])


def histories(results):
    """Read the displacement histories of the compared points.

    Args:
        results: A completed run of the example.

    Returns:
        The sample times in seconds and each point's displacement in mm, keyed by name.
    """
    with results["response"].open() as recorded:
        time = np.asarray(recorded.times)
        values = {}
        for name, position, component, _ in POINTS:
            point = recorded.nearest_point(position, tolerance=1.0e-6)
            values[name] = 1000.0 * recorded.point_history("displacement", point, component=component)
    if abs(time[-1] - FINAL_TIME) > 0.01 or not all(np.isfinite(v).all() for v in values.values()):
        raise ValueError(f"Expected finite histories to {FINAL_TIME} s")
    return time, values


def main():
    """Reduce the three runs and write, or check, the page's plot data."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("runs", type=Path, nargs="?", default=Path("example_outputs/dynamic_pile_soil_interaction"),
                        help="Folder holding the example's fixed, pml and rayleigh runs")
    parser.add_argument("--check", action="store_true", help="Fail if the published data is stale")
    args = parser.parse_args()

    plots = {name: {"x": "Time (s)", "y": label, "xTicks": [0, 2, 4, 6, 8, 10, 12], "series": []}
             for name, _, _, label in POINTS}
    for folder, label in BOUNDARIES:
        time, values = histories(newest_run(args.runs, folder))
        for name, history in values.items():
            points = [[round(float(t), 3), round(float(v), 4)] for t, v in zip(time, history, strict=True)]
            plots[name]["series"].append({"label": label, "kind": "line", "points": points})
            late = np.abs(history[time > 8.0]).max()
            print(f"{label:8s} {name}: peak {np.abs(history).max():.3f} mm, largest after 8 s {late:.4f} mm")

    destination = ASSETS / "boundaries.json"
    data = json.dumps(plots, allow_nan=False, separators=(",", ":")) + "\n"
    if args.check:
        if not destination.exists() or destination.read_text() != data:
            raise SystemExit("Stale plot data in boundaries.json. Run the generator without --check")
    else:
        destination.write_text(data)
    print(f"{'Checked' if args.check else 'Updated'} {destination.name}")


if __name__ == "__main__":
    main()
