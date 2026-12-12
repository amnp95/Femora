# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Export one checked geometry and a static preview for both soil columns."""

import argparse
from itertools import product
import json
import os
from pathlib import Path
import runpy
import tempfile
from unittest.mock import patch

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "examples/site_response"
OUTPUT = ROOT / "website/docs/assets/examples/soil-column"
COLORS = ["#315c6d", "#c59652", "#b65f3a"]


def column_data(elastic, nonlinear):
    """Encode a vertical stack of axis-aligned bricks from two assembled models.

    Args:
        elastic: Globals from the elastic example.
        nonlinear: Globals from the nonlinear example.

    Returns:
        The actual mesh levels and footprint, with properties by mesh part.

    Raises:
        ValueError: If the examples no longer share a conforming column mesh.
    """
    mesh = elastic["model"].assembled_mesh
    other = nonlinear["model"].assembled_mesh
    if not (np.array_equal(mesh.points, other.points) and
            np.array_equal(mesh.cells, other.cells) and
            np.array_equal(mesh.celltypes, other.celltypes)):
        raise ValueError("Soil column geometry differs between examples")
    x, y, z = (np.unique(axis) for axis in mesh.points.T)
    if (len(x) != 2 or len(y) != 2 or len(z) != mesh.n_cells + 1 or
            mesh.n_points != 4 * len(z) or not np.all(mesh.celltypes == 12)):
        raise ValueError("Expected one hexahedron per elevation interval")

    # Verify all eight corners before using a compact representation.
    order = np.argsort(mesh.cell_centers().points[:, 2])
    for i, cell in enumerate(order):
        corners = mesh.get_cell(int(cell)).points
        if set(map(tuple, corners)) != set(product(x, y, z[i:i + 2])):
            raise ValueError(f"Unexpected brick geometry at elevation {z[i]}")

    parts = []
    start = 0
    layers = nonlinear["LAYERS"]
    if len(layers) != len(elastic["LAYERS"]):
        raise ValueError("Different mesh part counts")
    for layer, other_layer in zip(elastic["LAYERS"], layers):
        name, shear, weight, thickness, size = layer
        label, soil, depth, spacing = other_layer
        properties = nonlinear["SOILS"][soil]
        if (name, thickness, size, shear, weight) != (
            label, depth, spacing, properties["shear_modulus"], properties["unit_weight"]
        ):
            raise ValueError(f"Different profiles for {name}")
        end = start + round(thickness / size)
        if end > mesh.n_cells or not np.allclose(np.diff(z[start:end + 1]), size):
            raise ValueError(f"Unexpected elevations in {name}")
        part = dict(name=name.replace("_", " ").title(), soil=soil.replace("_", " ").title(),
                    start=start, end=end, shearMPa=shear / 1e6, unitWeight=weight,
                    friction=properties["friction_angle"])
        for variant, grid in (("elastic", mesh), ("nonlinear", other)):
            tags = {}
            for field in ("MaterialTag", "Region", "MeshPartTag_celldata"):
                values = np.unique(grid.cell_data[field][order[start:end]])
                if len(values) != 1:
                    raise ValueError(f"Multiple {field} values in {name}")
                tags[field] = int(values[0])
            part[variant] = tags
        parts.append(part)
        start = end
    if start != mesh.n_cells:
        raise ValueError("Profile does not cover the column")
    return dict(x=x.tolist(), y=y.tolist(), z=z.tolist(), parts=parts, colors=COLORS)


def preview(data):
    """Draw a static profile from the exported elevations.

    Args:
        data: Column geometry and mesh part properties.

    Returns:
        SVG markup shared by both gallery cards and the viewer fallback.
    """
    z = data["z"]
    rows = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 460 200" '
            'font-family="system-ui, sans-serif" font-size="14" fill="#243b43">',
            '<title>Soil profile and mesh elevations</title>',
            '<rect width="460" height="200" fill="#f7f8f6"/>']
    soils = list(dict.fromkeys(part["soil"] for part in data["parts"]))
    for part in data["parts"]:
        color = COLORS[soils.index(part["soil"])]
        for i in range(part["start"], part["end"]):
            top = 10 - z[i + 1] * 10
            rows.append(f'<rect x="118" y="{top:g}" width="62" height="{(z[i+1]-z[i])*10:g}" '
                        f'fill="{color}" stroke="#203842" stroke-width=".7"/>')
    for soil in soils:
        parts = [part for part in data["parts"] if part["soil"] == soil]
        a, b = z[parts[0]["start"]], z[parts[-1]["end"]]
        mid = 10 - (a + b) * 5
        rows.append(f'<text x="199" y="{mid+5:g}">{soil} · {b-a:g} m</text>')
        rows.append(f'<text x="108" y="{15-b*10:g}" text-anchor="end">{-b+0:g} m</text>')
    rows.append(f'<text x="108" y="192" text-anchor="end">{-z[0]:g} m</text>')
    return "\n".join(rows + ["</svg>", ""])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    # The nonlinear example also writes Tcl. Isolate it and disable solver execution.
    previous = Path.cwd()
    with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ):
        os.environ.pop("FEMORA_OPENSEES", None)
        os.environ.setdefault("FEMORA_MOTIONS_DIR", str(ROOT / "examples/inputs/motions"))
        try:
            os.chdir(folder)
            elastic = runpy.run_path(str(SOURCE / "layered_elastic_soil_column.py"))
            nonlinear = runpy.run_path(str(SOURCE / "nonlinear_layered_soil_column.py"))
            data = column_data(elastic, nonlinear)
        finally:
            os.chdir(previous)
    assets = {"mesh.json": json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n",
              "profile.svg": preview(data)}
    for filename, content in assets.items():
        path = OUTPUT / filename
        if args.check:
            if not path.exists() or path.read_text() != content:
                raise SystemExit(f"Stale soil column asset: {filename}")
        else:
            OUTPUT.mkdir(parents=True, exist_ok=True)
            path.write_text(content)


if __name__ == "__main__":
    main()
