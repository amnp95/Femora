"""Publish the rotated two-pile bent's comparisons with the experiment.

Each angle takes about 15 minutes even on a GPU, so this script reduces
finished runs instead of running the example. Run the example once per angle, then:

    python scripts/rotated_bent_plots.py example_outputs/rotated_two_pile_bent

Each angle's newest run below ``angle_000``, ``angle_030``, ... is read.
"""

import argparse
import json
import math
from pathlib import Path

import h5py
import numpy as np
import pyvista as pv

from femora.results.run import load


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "website/docs/assets/examples/rotated-two-pile-bent"
MOTION = ROOT / "examples/inputs/motions/CFG2_ax_base_02g_avg.acc"
EXPERIMENT = ROOT / "examples/inputs/validation/rotated_two_pile_bent/selected_experiment_processed.h5"
ANGLES = (0, 30, 60, 90)
GRAVITY = 9.81
MOTION_DT = 0.0127
EXPERIMENT_TIME_SHIFT = 11.45
WINDOW = (10.0, 40.0)
PILE_X = 3.809
PILE_OUTER_RADIUS = 0.4953
PILE_INNER_RADIUS = 0.449072
CAP_BASE = 3.9
CAP_TOP = 7.28
# Free-field channel and sensor depth in metres, 10 m from the bent.
SOIL_SENSORS = (
    ("ax_soilTop_global", 0.5),
    ("ax_fixSoil_global", 2.6),
    ("ax_tipSoil_global", 5.876),
    ("ax_soilBottom_global", 21.0),
)
LEFT_PILE_BEAMS = 20  # 13 in the coupled soil, 1 in the top metre and 6 above the ground


def newest_run(runs, angle):
    """Return the newest completed run of one angle.

    Args:
        runs: Folder holding ``angle_000``, ``angle_030``, ... as the example writes them.
        angle: Bent orientation in degrees.

    Returns:
        The run's results, loaded from its manifest.
    """
    manifests = sorted((runs / f"angle_{angle:03d}").glob("*/results.json"),
                       key=lambda path: path.stat().st_mtime)
    if not manifests:
        raise FileNotFoundError(f"No completed run for {angle} degrees in {runs}")
    return load(manifests[-1])


def history(time, values):
    """Keep the displayed window of a time history, rounded for the page.

    Args:
        time: Sample times in seconds.
        values: Acceleration in g.

    Returns:
        Points ``[time, value]`` between 10 and 40 s.
    """
    keep = (time >= WINDOW[0]) & (time <= WINDOW[1])
    return [[round(float(t), 2), round(float(v), 4)] for t, v in zip(time[keep], values[keep], strict=True)]


def acceleration_plot(label, time, model, measured_time, measured=None):
    """Overlay a computed and, where it was recorded, a measured acceleration history.

    Args:
        label: The plot's vertical axis label, with its unit.
        time: Computed sample times in seconds.
        model: Computed acceleration in g.
        measured_time: Measured sample times on the record's clock.
        measured: Measured acceleration in g, or None where the test has no sensor.

    Returns:
        A line plot for the shared documentation viewer.
    """
    if not np.isfinite(model).all() or abs(time[-1] - 50.0) > 0.03:
        raise ValueError("Expected a finite history to 50 s")
    series = [{"label": "Femora", "kind": "line", "points": history(time, model)}]
    if measured is not None:
        series.append({"label": "Experiment", "kind": "line", "points": history(measured_time, measured)})
    return {"x": "Time (s)", "y": label, "xTicks": [10, 15, 20, 25, 30, 35, 40], "series": series}


def share_ticks(plots, axis, step):
    """Give a group of plots one symmetric axis, so their panels compare at a glance.

    Args:
        plots: The plots of one grid, changed in place.
        axis: ``"x"`` or ``"y"``.
        step: Spacing of the ticks.
    """
    column = 0 if axis == "x" else 1
    peak = max(abs(point[column]) for plot in plots for series in plot["series"] for point in series["points"])
    count = math.ceil(peak / step - 1e-9)
    ticks = [round(i * step, 6) for i in range(-count, count + 1)]
    if float(step).is_integer():
        ticks = [int(tick) for tick in ticks]
    for plot in plots:
        plot[f"{axis}Ticks"] = ticks


def accelerations(results, angle, measured_time, experiment):
    """Compute the bent-top and free-field accelerations of one run.

    Args:
        results: A completed run of the example.
        angle: Bent orientation in degrees.
        measured_time: Measured sample times on the record's clock.
        experiment: The open experiment file.

    Returns:
        The plots of this angle, keyed by name.
    """
    theta = math.radians(angle)
    samples = np.loadtxt(MOTION)
    with results["response"].open() as recorded:
        time = np.asarray(recorded.times)
        base = np.interp(time, np.arange(len(samples)) * MOTION_DT, samples * GRAVITY, right=0.0)
        cap = recorded.nearest_point((0.0, 0.0, CAP_TOP))
        cap_x = recorded.point_history("acceleration", cap, component="x") + base
        cap_y = recorded.point_history("acceleration", cap, component="y")
        soil = {}
        for channel, depth in SOIL_SENSORS:
            point = recorded.nearest_point((0.0, 10.0, -depth))
            soil[channel] = recorded.point_history("acceleration", point, component="x") + base

    plots = {}
    bent = {
        "x": (cap_x * math.cos(theta) + cap_y * math.sin(theta)) / GRAVITY,
        "y": (-cap_x * math.sin(theta) + cap_y * math.cos(theta)) / GRAVITY,
    }
    # The transverse channel is named ay_global; its axis convention is unconfirmed.
    for component, channel in (("x", "ax_local"), ("y", "ay_global")):
        path = f"bent_top/theta_{angle}/acceleration/{channel}"
        measured = experiment[f"{path}/values"][0] if path in experiment else None
        # The stored 90-degree channel has the opposite sign of the 30 and 60 degree ones.
        if measured is not None and angle == 90:
            measured = -measured
        plots[f"bent_{angle:03d}_{component}"] = acceleration_plot(
            f"{angle}°, local {component} (g)", time, bent[component], measured_time, measured)
    if angle == 0:
        for channel, depth in SOIL_SENSORS:
            measured = experiment[f"free_field/acceleration/{channel}/values"][0]
            plots[f"soil_{channel}"] = acceleration_plot(
                f"{depth:.3g} m depth, acceleration (g)", time, soil[channel] / GRAVITY, measured_time, measured)
    return plots


def moments(results, angle, experiment):
    """Compare the left pile's bending envelopes with the gauges of one run.

    Args:
        results: A completed run of the example.
        angle: Bent orientation in degrees.
        experiment: The open experiment file.

    Returns:
        The moment plots of this angle and the gauge comparison rows.
    """
    theta = math.radians(angle)
    with results["forces"].open() as recorded:
        mesh = recorded.mesh()
        steps = range(len(recorded.times))
        end_forces = np.stack([recorded.readers[0].cell_frame("force3D", step) for step in steps])
    centers = mesh.cell_centers().points
    local_x = centers[:, 0] * math.cos(theta) + centers[:, 1] * math.sin(theta)
    left = np.flatnonzero((mesh.celltypes == pv.CellType.LINE) & np.isclose(local_x, -PILE_X)
                          & (centers[:, 2] < CAP_BASE))
    left = left[np.argsort(centers[left, 2])]
    if len(left) != LEFT_PILE_BEAMS or not np.isfinite(end_forces[:, left]).all():
        raise ValueError(f"Expected {LEFT_PILE_BEAMS} finite beams in the left pile at {angle} degrees")
    end_z = mesh.points[[mesh.get_cell(int(beam)).point_ids for beam in left], 2]
    if not np.all(end_z[:, 1] > end_z[:, 0]):
        raise ValueError("Expected each beam's first end to be its lower end")

    # The section's first yield moment: the yield stress times its elastic section modulus.
    yield_stress = 255.0e3 if angle in (0, 90) else 130.0e3  # kPa
    modulus = math.pi * (PILE_OUTER_RADIUS**4 - PILE_INNER_RADIUS**4) / (4.0 * PILE_OUTER_RADIUS)
    yield_moment = round(yield_stress * modulus, 1)
    plots, rows = {}, []
    # Bending about the bent's local x and local y, in global components.
    for component, local, axis_x, axis_y in (("Mxx", "Local Mx", math.cos(theta), math.sin(theta)),
                                             ("Myy", "Local My", -math.sin(theta), math.cos(theta))):
        path = f"theta_{angle}/{component}"
        lower = (end_forces[:, left, 3] * axis_x + end_forces[:, left, 4] * axis_y) / 1000
        upper = -(end_forces[:, left, 9] * axis_x + end_forces[:, left, 10] * axis_y) / 1000
        elevation = end_z.ravel()
        maximum = np.column_stack((lower.max(axis=0), upper.max(axis=0))).ravel()
        minimum = np.column_stack((lower.min(axis=0), upper.min(axis=0))).ravel()
        envelope = [[round(float(m), 1), round(float(z), 3)] for m, z in zip(maximum, elevation)]
        envelope += [[round(float(m), 1), round(float(z), 3)] for m, z in zip(minimum, elevation)]
        plot = {
            "x": f"{local} (kN m)", "y": f"{angle}°, elevation (m)", "yTicks": [-15, -10, -5, 0, 5],
            "xReference": [-yield_moment, yield_moment],
            "series": [{"label": "Femora", "kind": "line", "points": envelope, "breaks": [len(elevation)]}],
        }
        plots[f"moment_{angle:03d}_{component}"] = plot
        if path not in experiment:
            continue
        gauge_z = experiment[f"{path}/depth"][()]
        gauge = experiment[f"{path}/moment"][()]
        measured = [[round(float(m), 1), round(float(z), 3)] for m, z in zip(gauge.max(axis=1), gauge_z)]
        measured += [[round(float(m), 1), round(float(z), 3)] for m, z in zip(gauge.min(axis=1), gauge_z)]
        plot["series"].append({"label": "Experiment", "kind": "scatter", "points": measured})
        for z, values in zip(gauge_z, gauge):
            beam = np.flatnonzero((end_z[:, 0] <= z + 1e-6) & (z <= end_z[:, 1] + 1e-6))[0]
            weight = (z - end_z[beam, 0]) / (end_z[beam, 1] - end_z[beam, 0])
            model = (1 - weight) * lower[:, beam] + weight * upper[:, beam]
            rows.append((angle, component, z, values.min(), values.max(), model.min(), model.max()))
    return plots, rows


def main():
    """Reduce the four runs and write, or check, the page's plot data."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("runs", type=Path, nargs="?", default=Path("example_outputs/rotated_two_pile_bent"),
                        help="Folder holding the example's angle_000 ... angle_090 runs")
    parser.add_argument("--check", action="store_true", help="Fail if the published data is stale")
    args = parser.parse_args()

    outputs = {"free_field.json": {}, "bent_top.json": {}, "moments.json": {}}
    rows = []
    with h5py.File(EXPERIMENT, "r") as experiment:
        measured_time = experiment["time"][()] - EXPERIMENT_TIME_SHIFT
        for angle in ANGLES:
            results = newest_run(args.runs, angle)
            for name, plot in accelerations(results, angle, measured_time, experiment).items():
                outputs["free_field.json" if name.startswith("soil") else "bent_top.json"][name] = plot
            plots, angle_rows = moments(results, angle, experiment)
            outputs["moments.json"].update(plots)
            rows += angle_rows
    # Each grid shares its axes, as the panels of one figure.
    share_ticks(outputs["free_field.json"].values(), "y", 0.25)
    share_ticks(outputs["bent_top.json"].values(), "y", 0.25)
    share_ticks(outputs["moments.json"].values(), "x", 6000.0)

    for name, plot in {**outputs["free_field.json"], **outputs["bent_top.json"]}.items():
        peaks = [np.abs(np.array(series["points"])[:, 1]).max() for series in plot["series"]]
        measured = f", measured {peaks[1]:.3f} g" if len(peaks) > 1 else ", not measured"
        print(f"{name}: peak {peaks[0]:.3f} g{measured}")
    print("angle component elevation  measured min / max  Femora min / max (kN m)")
    for row in rows:
        print("{:5d} {:>4} {:8.2f}  {:8.0f} / {:6.0f}  {:8.0f} / {:6.0f}".format(*row))

    for filename, plots in outputs.items():
        destination = ASSETS / filename
        data = json.dumps(plots, allow_nan=False, separators=(",", ":")) + "\n"
        if args.check:
            if not destination.exists() or destination.read_text() != data:
                raise SystemExit(f"Stale plot data in {filename}. Run the generator without --check")
        else:
            destination.write_text(data)
        print(f"{'Checked' if args.check else 'Updated'} {filename}")


if __name__ == "__main__":
    main()
