"""Publish the dynamic pile example's incident wave and boundary comparison.

Each boundary takes minutes to run, so this script reduces finished runs
instead of running the example. Run the example once with each ``BOUNDARY``,
then:

    python scripts/dynamic_pile_plots.py example_outputs/dynamic_pile_soil_interaction

Each boundary's newest run below ``fixed``, ``pml`` and ``rayleigh`` is read.
The incident wave comes from the example's own deconvolution, run again here.
"""

import argparse
import json
import os
from pathlib import Path
import tempfile

import numpy as np

from femora.results.run import load


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/soil_structure_interaction/dynamic_pile_soil_interaction.py"
# The example's wave-field block ends here; the analysis follows it.
WAVE_END = "    # --8<-- [end:drm]"
ASSETS = ROOT / "website/docs/assets/examples/dynamic-pile-soil-interaction"
BOUNDARIES = (("fixed", "Fixed"), ("pml", "PML"), ("rayleigh", "Rayleigh"))
FINAL_TIME = 12.0
# Point name, position in metres and the displacement component shown.
POINTS = (
    ("head_x", (0.0, 0.0, 2.0), "x", "Pile head, x displacement (mm)"),
    ("ground_x", (4.0, 0.0, 0.0), "x", "Ground 4 m from the pile, x displacement (mm)"),
    ("ground_z", (4.0, 0.0, 0.0), "z", "Ground 4 m from the pile, z displacement (mm)"),
)


def incident_wave():
    """Deconvolve the surface target as the example does.

    The example runs up to the end of its wave-field block, in a temporary
    folder, so the plot shows the motion its runs receive.

    Returns:
        The surface target and the incident motion in g, on the incident clock.
    """
    source = SOURCE.read_text()
    if source.count(WAVE_END) != 1:
        raise ValueError("Expected one end of the wave-field block in the example")
    previous = Path.cwd()
    with tempfile.TemporaryDirectory() as folder:
        try:
            os.chdir(folder)
            case = {"__name__": "__main__", "__file__": str(SOURCE)}
            exec(compile(source.split(WAVE_END)[0], str(SOURCE), "exec"), case)
        finally:
            os.chdir(previous)
    incident, surface, _ = case["transfer_function"].deconvolve(case["surface_motion"], return_all=True)
    if not (incident.unit_in_g and surface.unit_in_g and np.array_equal(incident.time, surface.time)):
        raise ValueError("Expected both motions in g on one clock")

    def line(label, motion):
        points = np.column_stack((motion.time, motion.acceleration)).round(6).tolist()
        return {"label": label, "kind": "line", "points": points}

    return {"x": "Time (s)", "y": "Acceleration (g)",
            "series": [line("Surface target", surface), line("Incident motion", incident)]}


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
    """Reduce the three runs and the incident wave and write, or check, the page's plot data."""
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

    for name, content in (("boundaries.json", plots), ("incident.json", {"incident": incident_wave()})):
        destination = ASSETS / name
        data = json.dumps(content, allow_nan=False, separators=(",", ":")) + "\n"
        if args.check:
            if not destination.exists() or destination.read_text() != data:
                raise SystemExit(f"Stale plot data in {name}. Run the generator without --check")
        else:
            destination.write_text(data)
        print(f"{'Checked' if args.check else 'Updated'} {name}")


if __name__ == "__main__":
    main()
