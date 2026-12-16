"""Publish the RC column section and ordered response histories."""

import os
from pathlib import Path
import subprocess

import numpy as np

from _publish_plots import publish

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/tutorials/rc_fiber_column.py"
DATA = ROOT / "website/docs/assets/tutorials/rc-fiber-column/results.json"


def section_data(case):
    """Collect the concrete patches and individual bars in millimetres.

    Args:
        case: Completed tutorial namespace.

    Returns:
        Patch bounds, cell counts and reinforcement coordinates for the viewer.
    """
    section = case["section"]
    patches = []
    for patch in section.patches:
        bounds = [round(1000 * x, 6) for x in (patch.y1, patch.z1, patch.y2, patch.z2)]
        patches.append(dict(material="core" if patch.material is case["core"] else "cover",
                            bounds=bounds, ny=patch.num_subdiv_y, nz=patch.num_subdiv_z))
    fibers = np.asarray(section._model_file_fibers())
    bars = fibers[fibers[:, 3] == case["steel"].tag, :3]
    concrete = fibers[fibers[:, 3] != case["steel"].tag]
    assert len(bars) == 8 and len(concrete) == 92
    np.testing.assert_allclose(concrete[:, 2].sum(), 0.25)
    return dict(patches=patches, bars=(bars * [1000, 1000, 1e6]).round(6).tolist())


def plot_data(case):
    """Check every load increment and compare the exported Tcl response.

    Args:
        case: Completed tutorial namespace.

    Returns:
        Plot series in loading order and the section geometry.
    """
    import femora as fm

    executable = os.environ.get("FEMORA_OPENSEES")
    if not executable:
        raise RuntimeError("Set FEMORA_OPENSEES to regenerate the comparison")
    case["model"].export_to_tcl("column.tcl", progress_callback=lambda *_: None)
    run = subprocess.run([executable, "column.tcl"], check=True, capture_output=True, text=True)
    if "FEMORA_PROGRESS|ERROR" in run.stdout + run.stderr:
        raise RuntimeError(run.stdout + run.stderr)
    with fm.results.open("column*.vtkhdf") as reference:
        tip = reference.nearest_point((0, 0, case["height"]), tolerance=1e-6)
        base = reference.mesh(0).cell_centers().points[:, 2].argmin()
        u_ref = 1000 * reference.point_history("displacement", tip, component="x")
        v_ref = -reference.cell_history("force3D", int(base))[:, 0]

    u, v = case["tip_mm"], case["shear"]
    steps = np.arange(1, 129)
    applied = np.interp(steps, [0, 10, 30, 62, 106, 128], [0, 50, -50, 110, -110, 0])
    np.testing.assert_allclose(v, applied, rtol=0, atol=1e-5)
    np.testing.assert_allclose(u, u_ref, rtol=0, atol=0.0001)
    np.testing.assert_allclose(v, v_ref, rtol=0, atol=0.013)

    def line(label, x, y):
        points = np.column_stack((x, y)).round(6).tolist()
        return dict(label=label, kind="line", points=[[0, 0], *points])

    return {
        "section": section_data(case),
        "loop": dict(x="Top displacement (mm)", y="Base shear (kN)",
                     xTicks=[-8, -4, 0, 4, 8], yTicks=[-120, -60, 0, 60, 120],
                     series=[line("Femora", u, v), line("OpenSees", u_ref, v_ref)]),
        "history": dict(x="Load step", y="Top displacement (mm)",
                        xTicks=[0, 32, 64, 96, 128], yTicks=[-8, -4, 0, 4, 8],
                        series=[line("Femora", steps, u)]),
    }


if __name__ == "__main__":
    publish(SOURCE, DATA, plot_data, extra_files={"section.json": ["section"]})
