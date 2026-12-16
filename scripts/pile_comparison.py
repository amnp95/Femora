"""Run the paired pile check and publish full profiles only after it passes."""

import json
import os
from pathlib import Path
import runpy
import shutil
import sys
import tempfile

import numpy as np
from femora.io.run_model import _executable


ROOT = Path(__file__).resolve().parents[1]
VERIFY = ROOT / "examples/verification/laterally_loaded_pile.py"
OUTPUT = ROOT / "website/docs/assets/examples/laterally-loaded-pile/comparison.json"


def compare():
    """Run the verification script in a clean folder with both solvers required.

    Returns:
        Femora and OpenSees profiles for each of the four penalty values.
    """
    exe = shutil.which(os.environ.get("FEMORA_OPENSEES") or "OpenSees")
    if exe is None:
        raise SystemExit("Set FEMORA_OPENSEES to the OpenSees executable to run the comparison.")
    os.environ["FEMORA_OPENSEES"] = str(Path(exe).resolve())
    os.environ["FEMORA_FEMORAX"] = str(_executable())
    previous = Path.cwd()
    with tempfile.TemporaryDirectory() as work:
        sys.path.insert(0, str(VERIFY.parent))
        try:
            os.chdir(work)
            case = runpy.run_path(str(VERIFY), run_name="__main__")
        finally:
            os.chdir(previous)
            sys.path.pop(0)
    if case["exact"] is None or set(case["penalties"]) != set(case["PENALTIES"]):
        raise RuntimeError("Missing solver profiles")
    return case["exact"], case["penalties"]


def overlays(exact, penalties):
    """Prepare displacement and moment plots on matching elevations.

    Args:
        exact: Femora profile from the exact tie.
        penalties: OpenSees profiles keyed by interface penalty.

    Returns:
        Two plots per penalty, with both solver histories on the same axes.
    """
    plots = {}
    for penalty, other in penalties.items():
        exponent = int(np.log10(penalty))
        for field, grid, count, label in (
            ("ux", "z", 21, "Lateral displacement (mm)"),
            ("moment", "z_element", 20, "Bending moment magnitude (kN m)"),
        ):
            np.testing.assert_allclose(exact[grid], other[grid], atol=1e-6, rtol=0)
            series = []
            for name, data in (("Femora", exact), ("OpenSees", other)):
                x = data[field] * 1000 if field == "ux" else np.abs(data[field]) / 1000
                points = np.column_stack((x, data[grid]))
                if points.shape != (count, 2) or not np.isfinite(points).all():
                    raise ValueError(f"Incomplete {name} {field} profile")
                series.append(dict(label=name, kind="line", points=points.round(6).tolist()))
            if field == "ux":
                ticks = [-4, 0, 8, 16, 24, 32] if exponent == 8 else [-1, 0, 2, 4, 6, 8, 9]
            else:
                ticks = [0, 300, 600, 900, 1200, 1500] if exponent == 8 else [0, 300, 600, 900, 1200]
            plots[f"{field}-{exponent}"] = dict(
                x=label, y="Elevation (m)", xTicks=ticks, yTicks=[-10, -8, -6, -4, -2, 0, 1], series=series,
            )
    return plots


if __name__ == "__main__":
    plots = overlays(*compare())
    OUTPUT.write_text(json.dumps(plots, allow_nan=False, separators=(",", ":")) + "\n")
    print(f"Published {OUTPUT.name}")
