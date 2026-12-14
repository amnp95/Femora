"""Publish the embankment viewer and ground profiles from two Femora runs."""

from pathlib import Path

import numpy as np

from _publish_plots import publish

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/construction/embankment.py"
DATA = ROOT / "website/docs/assets/examples/embankment/results.json"


def read_frames(run, heights):
    """Read the active cells and check vertical equilibrium for each placement.

    Args:
        run: Completed Femora run.
        heights: Active fill heights including the initial foundation.

    Returns:
        Mesh rows, stage snapshots and final profiles at the original ground.
    """
    with run.open() as response:
        mesh = response.mesh()
        assert response.number_of_steps == len(heights)
        assert mesh.n_cells == 800
        centers = mesh.cell_centers().points
        order = np.lexsort((centers[:, 0], centers[:, 2]))
        z = centers[order, 2]
        nodes = mesh.cells.reshape(-1, 9)[order, 1:]
        points = mesh.points
        edge = np.flatnonzero((points[:, 1] == 0) & (points[:, 2] == 0))
        edge = edge[np.argsort(points[edge, 0])]
        x = points[edge, 0]
        rows = np.unique(z, return_counts=True)[1]
        frames = []
        fields = dict(points=points.tolist(), cells=nodes.tolist(), steps=[])
        for step, height in enumerate(heights):
            disp = np.concatenate(list(response.iter_blocks("displacement", step=step)))
            if step == 0:
                initial = disp
            movement = 1000 * (disp - initial)
            settlement = -movement[:, 2]
            np.testing.assert_allclose(settlement[edge], settlement[edge[::-1]], atol=1e-5)
            active = z < height
            stress = np.concatenate(list(response.iter_blocks(
                "stress3D6", location="cell", component=2, step=step,
            )))[order]
            # Extrapolate the bottom row's center stresses through half a brick.
            support = -stress[z == z.min()].sum() * 0.5 + 40 * 0.25 * 2 * 9.81
            fill_area = np.count_nonzero(active & (z > 0)) * 0.25
            weight = (160 * 2 + fill_area * 1.9) * 9.81
            np.testing.assert_allclose(support, weight, rtol=1e-7)
            surface = np.flatnonzero((points[:, 0] == 0) & (points[:, 1] == 0)
                                     & (points[:, 2] == height)).item()
            np.testing.assert_allclose(movement[:, 1], 0, atol=1e-6)
            fields["steps"].append(dict(
                displacement=movement[:, [0, 2]].round(5).tolist(),
                stress=stress[active].reshape(-1).round(4).tolist(),
            ))
            frames.append(dict(
                ground=round(float(settlement[edge[len(edge) // 2]]), 3),
                surface=round(float(settlement[surface]), 3),
                values=settlement[nodes[active]].mean(axis=1).round(4).tolist(),
            ))
        vertical = np.column_stack((x, settlement[edge]))
        lateral = np.column_stack((x, movement[edge, 0]))
        return rows.tolist(), frames, fields, vertical, lateral


def plot_data(case):
    """Compare the four fill layers with one placement on the same foundation.

    Args:
        case: Completed staged example.

    Returns:
        Step snapshots and paired displacement profiles in millimetres.
    """
    rows, frames, fields, settlement, spreading = read_frames(case["results"], [0, 1, 2, 3, 4])
    model = case["model"]
    model.process.clear()
    placement = model.actions.activate(meshparts=case["layers"])
    model.process.add_step(case["recorder"], "Record displacement and stress")
    model.process.add_step(case["gravity"], "Equilibrate the foundation")
    model.process.add_step(placement, "Place all the fill")
    model.process.add_step(case["gravity"], "Equilibrate the embankment")
    _, single, other, full_settlement, full_spreading = read_frames(model.run(), [0, 4])
    frames.append(single[-1])
    assert fields["points"] == other["points"] and fields["cells"] == other["cells"]
    fields["steps"].append(other["steps"][-1])
    for step, frame in zip(fields["steps"], frames):
        step.update(ground=frame["ground"], surface=frame["surface"])

    def profile(label, staged, full):
        return dict(x="Distance from centerline (m)", y=label, xTicks=[-20, -10, 0, 10, 20],
                    series=[dict(label="Four fill layers", kind="line", points=staged.round(5).tolist()),
                            dict(label="All at once", kind="line", points=full.round(5).tolist())])

    return {
        "fields": fields,
        "section": dict(rows=rows, frames=frames),
        "settlement": profile("Settlement (mm)", settlement, full_settlement),
        "spreading": profile("Horizontal movement (mm)", spreading, full_spreading),
    }


if __name__ == "__main__":
    publish(SOURCE, DATA, plot_data, extra_files={"stages.json": ["section"], "fields.json": ["fields"]})
