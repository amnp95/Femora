"""Validate and publish the four lift profiles and the full-height reference."""

import os
from pathlib import Path
import subprocess

import femora as fm
import numpy as np

from _publish_plots import publish

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/construction/staged_construction.py"
DATA = ROOT / "website/docs/assets/examples/staged-construction/results.json"


def profiles(case, response, count):
    """Check active nodes and cells against one-dimensional compression.

    Args:
        case: Executed example.
        response: Open results for the staged or full-height run.
        count: Number of equal lifts used to build the fill.

    Returns:
        Settlement and stress plots for each recorded stage.
    """
    if count > 1:
        assert response.number_of_steps == count
    mesh = response.mesh()
    z = np.asarray(case["elevations"])
    centers = mesh.cell_centers().points[:, 2]
    modulus = case["E"] * (1 - case["nu"]) / ((1 + case["nu"]) * (1 - 2 * case["nu"]))
    weight = case["unit_weight"]
    h = case["height"] / count
    plots = {}
    edge = np.flatnonzero((mesh.points[:, 0] == 0) & (mesh.points[:, 1] == 0))
    edge = edge[np.argsort(mesh.points[edge, 2])]
    np.testing.assert_allclose(mesh.points[edge, 2], z)
    for step in range(count):
        # OpenSees records all ten gravity increments for the full-height case.
        sample = step if count > 1 else response.number_of_steps - 1
        top = (step + 1) * h
        active = z[z <= top]
        uz = np.concatenate(list(response.iter_blocks("displacement", step=sample, component="z")))
        settlement = -1000 * uz[edge[:len(active)]]
        stress = np.concatenate(list(response.iter_blocks(
            "stress3D6", location="cell", step=sample, component=2,
        )))
        cells = centers < top
        np.testing.assert_allclose(stress[cells], -weight * (top - centers[cells]), atol=1e-7, rtol=0)

        # A node shared by two lifts began moving with the lower one.
        bottom = np.maximum(0, np.ceil(active / h) - 1) * h
        exact = 1000 * weight / modulus * (top * active - (active**2 + bottom**2) / 2)
        np.testing.assert_allclose(settlement, exact, atol=1e-7, rtol=0)
        curves = []
        breaks = []
        for lift in range(step + 1):
            if lift:
                breaks.append(len(curves))
            a = lift * h
            levels = np.linspace(a, a + h, 25)
            u = 1000 * weight / modulus * (top * levels - (levels**2 + a**2) / 2)
            curves.extend(np.column_stack((u, levels)).round(6).tolist())

        name = f"lift{step + 1}" if count > 1 else "full"
        plots[name] = dict(
            x="Settlement (mm)", y="Elevation (m)", xTicks=[0, 2, 4, 6, 8, 10],
            yTicks=[0, 2, 4, 6, 8],
            series=[
                dict(label="Analytical", kind="line", points=curves, breaks=breaks),
                dict(label="Femora", kind="scatter",
                     points=np.column_stack((settlement, active)).round(6).tolist()),
            ],
        )
        if step + 1 == count:
            plots["stress"] = dict(
                x="Vertical compression (kPa)", y="Elevation (m)",
                xTicks=[0, 40, 80, 120, 160], yTicks=[0, 2, 4, 6, 8],
                series=[
                    dict(label="Analytical", kind="line", points=[[weight * top, 0], [0, top]]),
                    dict(label="Femora", kind="scatter",
                         points=np.column_stack((-stress, centers)).round(6).tolist()),
                ],
            )
    return plots


def plot_data(case):
    """Compare the same mesh with and without lift activation.

    Args:
        case: Globals from the staged example.

    Returns:
        Four staged profiles, the full-height reference and final stress.
    """
    with case["results"].open() as response:
        plots = profiles(case, response, case["lift_count"])
        points = response.mesh().points
        plots["mesh"] = dict(x=np.unique(points[:, 0]).tolist(), y=np.unique(points[:, 1]).tolist(),
                             z=np.unique(points[:, 2]).tolist(), lifts=case["lift_count"])

    model = case["model"]
    model.process.clear()
    model.process.add_step(case["recorder"], "Record settlement and stress")
    model.process.add_step(case["gravity"], "Place all lifts together")
    with model.run().open() as response:
        full = profiles(case, response, 1)
    plots["full"] = full["full"]

    if executable := os.environ.get("FEMORA_OPENSEES"):
        model.export_to_tcl("fill.tcl")
        subprocess.run([executable, "fill.tcl"], check=True, capture_output=True)
        with fm.results.open("fill*.vtkhdf") as reference:
            profiles(case, reference, 1)
    return plots


if __name__ == "__main__":
    publish(SOURCE, DATA, plot_data, extra_files={"mesh.json": ["mesh"]})
