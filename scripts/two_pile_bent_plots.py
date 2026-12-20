"""Publish the two-pile bent's response to the DRM wave.

The run takes tens of minutes, so this script reduces a finished run instead
of running the example. Run the example once, then:

    python scripts/two_pile_bent_plots.py example_outputs/two_pile_bent_drm

The newest run below the given folder is read.
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pyvista as pv

from femora.results.run import load


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "website/docs/assets/examples/two-pile-bent-drm"
FINAL_TIME = 4.0
PILE_X = 2.5
CAP_Z = 3.0
PILE_BEAMS = 16


def newest_run(runs):
    """Return the newest completed run of the example.

    Args:
        runs: Folder the example writes its runs to.

    Returns:
        The run's results, loaded from its manifest.
    """
    manifests = sorted(runs.glob("*/results.json"), key=lambda path: path.stat().st_mtime)
    if not manifests:
        raise FileNotFoundError(f"No completed run in {runs}")
    return load(manifests[-1])


def pile_beams(mesh, x):
    """Find one pile's beams, from the tip upward.

    Args:
        mesh: The recorded mesh.
        x: The pile's x coordinate in metres.

    Returns:
        The beams' cell indices and the elevations of their lower and upper ends.
    """
    centers = mesh.cell_centers().points
    beams = np.flatnonzero((mesh.celltypes == pv.CellType.LINE) & np.isclose(centers[:, 0], x)
                           & (centers[:, 2] < CAP_Z - 1.0e-6))
    beams = beams[np.argsort(centers[beams, 2])]
    if len(beams) != PILE_BEAMS:
        raise ValueError(f"Expected {PILE_BEAMS} beams in the pile at x = {x} m, found {len(beams)}")
    ends = np.array([mesh.get_cell(int(beam)).point_ids for beam in beams])
    end_z = mesh.points[ends, 2]
    if not np.all(end_z[:, 1] > end_z[:, 0]):
        raise ValueError("Expected each beam's first end to be its lower end")
    return beams, ends, end_z


def envelope(values, elevations):
    """Turn a quantity's largest and smallest values along a pile into one plotted line.

    Args:
        values: Values at each step and position along the pile.
        elevations: Elevation of each position in metres.

    Returns:
        Points ``[value, elevation]``: the maximum upward, then the minimum, and the break between them.
    """
    maximum = [[round(float(v), 4), round(float(z), 3)] for v, z in zip(values.max(axis=0), elevations)]
    minimum = [[round(float(v), 4), round(float(z), 3)] for v, z in zip(values.min(axis=0), elevations)]
    return maximum + minimum, len(maximum)


def symmetric_ticks(values):
    """Choose axis ticks centred on zero that cover the values.

    Args:
        values: The values the axis shows.

    Returns:
        Ticks from ``-limit`` to ``limit`` in a few equal steps on each side of zero.
    """
    largest = float(np.abs(values).max())
    unit = 10.0 ** math.floor(math.log10(largest / 3.0))
    step = next(n * unit for n in (1, 2, 2.5, 5, 10) if n * unit >= largest / 3.0)
    count = math.floor(largest / step) + 1
    return [round(k * step, 6) for k in range(-count, count + 1)]


def main():
    """Reduce the run and write, or check, the page's plot data."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("runs", type=Path, nargs="?", default=Path("example_outputs/two_pile_bent_drm"),
                        help="Folder holding the example's runs")
    parser.add_argument("--check", action="store_true", help="Fail if the published data is stale")
    args = parser.parse_args()

    results = newest_run(args.runs)
    with results["response"].open() as recorded:
        time = np.asarray(recorded.times)
        mesh = recorded.mesh()
        heads = {}
        for label, position in (("Left pile head", (-PILE_X, 0.0, CAP_Z)), ("Beam centre", (0.0, 0.0, CAP_Z)),
                                ("Right pile head", (PILE_X, 0.0, CAP_Z))):
            point = recorded.nearest_point(position, tolerance=1.0e-6)
            heads[label] = 1000.0 * recorded.point_history("displacement", point, component="x")
        piles = {}
        for label, x in (("Left pile", -PILE_X), ("Right pile", PILE_X)):
            beams, ends, end_z = pile_beams(mesh, x)
            nodes = np.append(ends[:, 0], ends[-1, 1])
            # The pile's own beam nodes, read by mesh index: buried ones share their position with soil nodes.
            displacement = np.column_stack(
                [recorded.readers[0].point_history("displacement", int(node), "x") for node in nodes])
            forces = np.stack([recorded.readers[0].cell_frame("force3D", step)[beams]
                               for step in range(len(time))])
            # Bending about global y; the upper end's moment is reversed so both ends share one sign.
            lower = forces[:, :, 4] / 1000.0
            upper = -forces[:, :, 10] / 1000.0
            # Above the ground the beams' end moments, which agree at every node there. Below it the interface
            # applies moments at the nodes, so each beam's moment at its middle, exact for the beam, is used.
            buried = end_z[:, 1] <= 1.0e-6
            moment = np.column_stack((lower[:, 0], (lower[:, buried] + upper[:, buried]) / 2.0,
                                      lower[:, ~buried][:, :1], upper[:, ~buried]))
            moment_z = np.concatenate(([end_z[0, 0]], end_z[buried].mean(axis=1), end_z[~buried][:1, 0],
                                       end_z[~buried][:, 1]))
            piles[label] = (1000.0 * displacement, mesh.points[nodes, 2], moment, moment_z)
    if abs(time[-1] - FINAL_TIME) > 0.01 or not all(np.isfinite(v).all() for v in heads.values()):
        raise ValueError(f"Expected finite histories to {FINAL_TIME} s")

    plots = {"heads": {"x": "Time (s)", "y": "x displacement (mm)", "xTicks": [0, 1, 2, 3, 4], "series": [
        {"label": label, "kind": "line",
         "points": [[round(float(t), 3), round(float(v), 4)] for t, v in zip(time, history, strict=True)]}
        for label, history in heads.items()]}}
    # Both profiles span equal ranges on either side of zero.
    plots["displacement"] = {"x": "x displacement (mm)", "y": "Elevation (m)", "yTicks": [-5, -3, -1, 1, 3],
                             "xTicks": symmetric_ticks([pile[0] for pile in piles.values()]), "series": []}
    plots["moment"] = {"x": "My (kN m)", "y": "Elevation (m)", "yTicks": [-5, -3, -1, 1, 3],
                       "xTicks": symmetric_ticks([pile[2] for pile in piles.values()]), "series": []}
    for label, (displacement, node_z, moment, moment_z) in piles.items():
        points, split = envelope(displacement, node_z)
        plots["displacement"]["series"].append({"label": label, "kind": "line", "points": points, "breaks": [split]})
        points, split = envelope(moment, moment_z)
        plots["moment"]["series"].append({"label": label, "kind": "line", "points": points, "breaks": [split]})
    for label, history in heads.items():
        print(f"{label}: peak x displacement {np.abs(history).max():.3f} mm")
    for label, (displacement, _, moment, _) in piles.items():
        print(f"{label}: largest |x| {np.abs(displacement).max():.3f} mm, largest |My| {np.abs(moment).max():.1f} kN m")

    destination = ASSETS / "response.json"
    data = json.dumps(plots, allow_nan=False, separators=(",", ":")) + "\n"
    if args.check:
        if not destination.exists() or destination.read_text() != data:
            raise SystemExit("Stale plot data in response.json. Run the generator without --check")
    else:
        destination.write_text(data)
    print(f"{'Checked' if args.check else 'Updated'} {destination.name}")


if __name__ == "__main__":
    main()
