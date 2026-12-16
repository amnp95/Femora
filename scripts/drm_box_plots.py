"""Publish Tutorial 05 from a Femora run and its direct OpenSees export."""

import os
from pathlib import Path
import subprocess

import femora as fm
import h5py
import numpy as np

from _publish_plots import publish

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/tutorials/drm_box.py"
DATA = ROOT / "website/docs/assets/tutorials/drm-box/results.json"


def plot_data(case):
    """Check both solutions against the free field and sample a central section.

    Args:
        case: Completed tutorial namespace.

    Returns:
        Surface histories, solver comparisons and a time series of mesh sections.
    """
    case["model"].export_to_tcl("box.tcl")
    subprocess.run([os.environ["FEMORA_OPENSEES"], "box.tcl"], check=True)
    with h5py.File(case["drm_file"]) as file:
        data = file["DRM_Data"]
        row = int(data["data_location"][np.argmax(data["xyz"][:, 2])])
        displacement = data["displacement"][row]
        dt = float(file["DRM_Metadata/dt"][()])

    # Use the same centered acceleration reference as the verification case.
    acceleration = np.zeros_like(displacement)
    acceleration[1:-1] = np.diff(displacement, n=2) / dt**2
    expected_time = dt * np.arange(len(displacement))
    assert expected_time[-1] >= 0.4
    pulse = np.column_stack((case["time"], case["pulse"]))
    plots = {"pulse": dict(x="Time (s)", y="Acceleration (g)", series=[
        dict(label="Surface pulse", kind="line", points=pulse.round(6).tolist())
    ])}
    with case["results"].open() as response, fm.results.open("box0.vtkhdf") as other:
        times = np.asarray(response.times)
        np.testing.assert_allclose(times, other.times, atol=1e-10)
        for field, expected, label, scale in [
            ("acceleration", acceleration, "Acceleration (m/s²)", 1),
            ("displacement", displacement, "Displacement (mm)", 1000),
        ]:
            actual = np.asarray(response.point_history(field, case["center"], component="x"))
            center = other.nearest_point((0, 0, 0), tolerance=1e-6)
            reference = np.asarray(other.point_history(field, center, component="x"))
            target = np.interp(times, expected_time, expected)
            peak = np.max(np.abs(expected))
            error = np.max(np.abs(actual - target)) / peak
            difference = np.max(np.abs(actual - reference)) / peak
            print(field, "free field", error, "solver difference", difference)
            assert error < 0.05 and difference < 1e-8
            series = []
            for name, values in [("Femora", actual), ("Free field", target), ("OpenSees", reference)]:
                points = np.column_stack((times, scale * values))
                series.append(dict(label=name, kind="line", points=points.round(7).tolist()))
            plots[field] = dict(x="Time (s)", y=label, series=series[:2])
            plots["compare_" + field] = dict(x="Time (s)", y=label, series=series[::2])

        mesh = response.mesh()
        x, y, z = [np.unique(axis) for axis in mesh.points.T]
        assert mesh.n_cells == 2560 and (len(x), len(y), len(z)) == (21, 9, 17)
        section = np.flatnonzero(mesh.points[:, 1] == 0)
        section = section[np.lexsort(mesh.points[section][:, [0, 2]].T)]
        assert len(section) == len(x) * len(z)
        frames = []
        for step in range(len(times)):
            values = np.concatenate(list(response.iter_blocks("acceleration", step=step)))
            frames.append(values[section, 0])
        frames = np.asarray(frames)
        np.testing.assert_allclose(frames[:, -11], case["acceleration"], atol=1e-9)
        print("section", frames.shape, np.max(np.abs(frames)), "time", times[[0, -1]])
        plots["wave"] = dict(x=x.tolist(), y=y.tolist(), z=z.tolist(), time=times.round(5).tolist(),
                             acceleration=frames.round(3).tolist())
    return plots


if __name__ == "__main__":
    publish(SOURCE, DATA, plot_data, extra_files={"wave.json": ["wave"]})
