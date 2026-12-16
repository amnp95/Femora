# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Save the exterior mesh and interface selection for the documentation viewer."""

import argparse
import json
from pathlib import Path
import runpy

import numpy as np
import pyvista as pv


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "examples/soil_structure_interaction/laterally_loaded_pile.py"
DESTINATION = ROOT / "website/docs/assets/examples/laterally-loaded-pile/mesh.json"


def surface(mesh, ids):
    """Extract the exposed brick faces without triangulating element edges.

    Args:
        mesh: Assembled Femora mesh.
        ids: Indices of the soil cells to display.

    Returns:
        Surface points and quadrilateral connectivity.
    """
    cells = mesh.extract_cells(ids)
    if not np.all(cells.celltypes == pv.CellType.HEXAHEDRON):
        raise ValueError("Expected soil bricks")
    skin = cells.extract_surface()
    faces = skin.faces.reshape(-1, 5)
    if not np.all(faces[:, 0] == 4):
        raise ValueError("Expected quadrilateral faces")
    return {"points": skin.points.astype(float).round(7).tolist(),
            "faces": faces[:, 1:].tolist(), "count": len(ids)}


def mesh_data(case):
    """Collect the assembled pile and the cells used by the interface plot.

    Args:
        case: Globals of the assembled pile example.

    Returns:
        The two soil surfaces, ordered beam nodes and pile radius.
    """
    mesh = case["model"].assembled_mesh
    interface = case["pile_soil_interface"]
    soil = np.flatnonzero(mesh.celltypes == pv.CellType.HEXAHEDRON)
    # Use the same selection as EmbeddedBeamSolidInterface.plot.
    selected = sorted({int(i) for path in interface._instance_embeddedinfo_list
                       for _, cells in path.beams_solids for i in cells})
    if not selected or not np.isin(selected, soil).all():
        raise ValueError("Missing or invalid interface cells")
    lines = mesh.cells_dict[pv.CellType.LINE]
    nodes = np.unique(lines)
    nodes = nodes[np.argsort(mesh.points[nodes, 2])]
    pile = mesh.points[nodes].astype(float)
    if (not np.allclose(pile[:, :2], pile[0, :2]) or
            not np.array_equal(lines, np.column_stack((nodes[:-1], nodes[1:])))):
        raise ValueError("Expected one vertical pile ordered from tip to head")
    return {"soil": surface(mesh, soil), "interface": surface(mesh, selected),
            "pile": pile.round(7).tolist(), "radius": interface.radius}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = mesh_data(runpy.run_path(str(SOURCE)))
    content = json.dumps(data, allow_nan=False, separators=(",", ":")) + "\n"
    if args.check:
        if not DESTINATION.exists() or DESTINATION.read_text() != content:
            raise SystemExit("Stale pile mesh. Run the generator without --check")
    else:
        DESTINATION.write_text(content)
    print(f"{data['soil']['count']} bricks, {data['interface']['count']} selected, "
          f"{len(data['pile']) - 1} beams")


if __name__ == "__main__":
    main()
