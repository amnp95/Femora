"""Check the Steel02 bar and save a small, ordered stress–strain loop."""

import os
from pathlib import Path
import subprocess

import numpy as np

from _publish_plots import publish


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/tutorials/steel02.py"
DATA = ROOT / "website/docs/assets/tutorials/steel02/results.json"


def compare_opensees(case, executable):
    """Compare all recorded forces and extensions with the same model in Tcl.

    Args:
        case: Completed Python example.
        executable: OpenSees executable with VTKHDF support.
    """
    import femora as fm

    case["model"].export_to_tcl("steel02.tcl", progress_callback=lambda *_: None)
    run = subprocess.run(
        [executable, "steel02.tcl"], check=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True,
    )
    if "FEMORA_PROGRESS|ERROR" in run.stdout:
        raise RuntimeError(run.stdout)
    with fm.results.open("bar*.vtkhdf") as reference:
        node = reference.nearest_point((case["LENGTH"], 0, 0), tolerance=1e-6)
        extension = reference.point_history("displacement", node, component="x")
        force = reference.cell_history("force3D", 0)[:, 0]
    np.testing.assert_allclose(extension, case["extension"], atol=1e-5, rtol=0)
    np.testing.assert_allclose(force, case["end_forces"][:, 0], atol=0.01, rtol=0)


def plot_data(case):
    """Check force equilibrium and the first loading branch before sampling.

    Args:
        case: Globals from the completed Steel02 example.

    Returns:
        Stress versus strain in loading order, including every reversal.
    """
    stress, strain = case["stress"], case["strain"]
    applied = np.interp(np.arange(1, 2161), [0, 360, 1080, 1800, 2160], [0, 360, -360, 360, 0])
    np.testing.assert_allclose(stress, applied, atol=1e-5, rtol=0)
    # On first loading the normalized Steel02 curve has constant curvature R0.
    ratio = strain[:360] * 200_000 / 350
    initial = 350 * (0.02 * ratio + 0.98 * ratio / (1 + ratio**15)**(1 / 15))
    np.testing.assert_allclose(stress[:360], initial, atol=1e-6, rtol=0)
    if not np.isfinite(strain).all() or not 0 < strain[-1] < strain[1799]:
        raise ValueError("Expected tensile residual strain after unloading")
    if os.environ.get("FEMORA_OPENSEES"):
        compare_opensees(case, os.environ["FEMORA_OPENSEES"])

    # Sample more densely near yield. Keep step order through both reversals.
    indices = np.flatnonzero((np.arange(1, 2161) % 20 == 0) | (abs(applied) >= 340))
    points = [[0, 0]] + [[round(float(strain[i] * 100), 5), round(float(stress[i]))] for i in indices]
    return {
        "loop": {
            "x": "Axial strain (%)", "y": "Stress (MPa)",
            "xTicks": [-0.8, -0.4, 0, 0.4, 0.8, 1.2],
            "yTicks": [-400, -200, 0, 200, 400],
            "series": [
                {"label": "Steel02", "kind": "line", "points": points},
                {"label": "After unloading", "kind": "scatter", "points": [points[-1]]},
            ],
        },
    }


if __name__ == "__main__":
    publish(SOURCE, DATA, plot_data)
