# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Save the meshes of the two PML examples for the documentation viewer.

Each example is assembled, not run, once for every outer boundary it offers. The
exposed faces of each soil region are kept, with the beam elements and the
nodal masses.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pyvista as pv


ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples/soil_structure_interaction"
ASSETS = ROOT / "website/docs/assets/examples"
# Example script, page folder, soil mesh parts with their labels, and the
# boundaries to build. The viewer opens on PML, the scripts' own setting.
CASES = (
    ("dynamic_pile_soil_interaction.py", "dynamic-pile-soil-interaction",
     {"soft_layer": "Upper soil", "stiff_layer": "Lower soil"}, ("Fixed", "PML", "Rayleigh")),
    ("two_pile_bent_drm.py", "two-pile-bent-drm", {"soil": "Soil"}, ("PML",)),
)
SETTING = 'BOUNDARY = "PML"'


def build(script, boundary):
    """Assemble an example's model without running it.

    Args:
        script: Example file name.
        boundary: Outer boundary to set, for an example that offers several.

    Returns:
        The example's globals after assembly.
    """
    source = (EXAMPLES / script).read_text()
    if boundary != "PML":
        if source.count(SETTING) != 1:
            raise ValueError(f"Expected one {SETTING} in {script}")
        source = source.replace(SETTING, f'BOUNDARY = "{boundary}"')
    case = {"__name__": "documentation_viewer", "__file__": str(EXAMPLES / script)}
    exec(compile(source, str(EXAMPLES / script), "exec"), case)
    return case


def surface(mesh, ids, label):
    """Extract the exposed brick faces of a set of cells.

    Args:
        mesh: Assembled Femora mesh.
        ids: Indices of the cells.
        label: Name shown in the viewer.

    Returns:
        Surface points and quadrilateral connectivity, with the cell count.
    """
    cells = mesh.extract_cells(ids)
    if not np.all(cells.celltypes == pv.CellType.HEXAHEDRON):
        raise ValueError("Expected soil bricks")
    skin = cells.extract_surface()
    faces = skin.faces.reshape(-1, 5)
    if not np.all(faces[:, 0] == 4):
        raise ValueError("Expected quadrilateral faces")
    return {"label": label, "points": skin.points.astype(float).round(4).tolist(),
            "faces": faces[:, 1:].tolist(), "count": len(ids)}


def regions(case, layers):
    """Split an assembled model into its soil regions, beams and masses.

    The DRM layer is the outer brick layer of the physical soil: the bricks with
    a node on its sides or base.

    Args:
        case: Globals of the assembled example.
        layers: Soil mesh part names with their labels.

    Returns:
        The soil layers' and the DRM layer's surfaces, the absorbing layer's
        surface (None without one), the beam segments and the mass positions.
    """
    model = case["model"]
    mesh = model.assembled_mesh
    absorbing = np.zeros(mesh.n_cells, dtype=bool)
    if "AbsorbingRegion" in mesh.cell_data:
        absorbing = np.asarray(mesh.cell_data["AbsorbingRegion"]) > 0
    physical = (mesh.celltypes == pv.CellType.HEXAHEDRON) & ~absorbing
    soil = mesh.extract_cells(np.flatnonzero(physical))
    xmin, xmax, ymin, ymax, zmin, _ = soil.bounds
    x, y, z = soil.points.T
    outer = (np.isclose(x, xmin) | np.isclose(x, xmax) | np.isclose(y, ymin) |
             np.isclose(y, ymax) | np.isclose(z, zmin))
    drm = np.zeros(mesh.n_cells, dtype=bool)
    drm[soil.cell_data["vtkOriginalCellIds"]] = outer[soil.cells.reshape(-1, 9)[:, 1:]].any(axis=1)
    parts = np.asarray(mesh.cell_data["MeshPartTag_celldata"])
    found = [surface(mesh, np.flatnonzero(physical & ~drm & (parts == model.meshpart.get(name).tag)), label)
             for name, label in layers.items()]
    found.append(surface(mesh, np.flatnonzero(drm), "DRM layer"))
    absorber = surface(mesh, np.flatnonzero(absorbing), "Absorbing layer") if absorbing.any() else None
    lines = mesh.extract_cells(np.flatnonzero(mesh.celltypes == pv.CellType.LINE))
    segments = lines.points[lines.cells.reshape(-1, 3)[:, 1:]].astype(float).round(4).tolist()
    mass = np.asarray(mesh.point_data["Mass"])
    masses = mesh.points[np.abs(mass).max(axis=1) > 0].astype(float).round(4).tolist()
    return found, absorber, segments, masses


def mesh_data(script, layers, boundaries):
    """Collect one example's meshes for every boundary it offers.

    Args:
        script: Example file name.
        layers: Soil mesh part names with their labels.
        boundaries: Outer boundaries to build.

    Returns:
        The boundary shown first, the soil regions, the absorbing layer per
        boundary (None for fixed faces), the beam segments with their radius,
        and the mass positions.
    """
    data = {"boundary": "PML", "absorbers": {}}
    for boundary in boundaries:
        case = build(script, boundary)
        found, absorber, segments, masses = regions(case, layers)
        if not data["absorbers"]:
            data.update(regions=found, beams=segments, radius=case["pile_diameter"] / 2.0, masses=masses)
        elif [r["count"] for r in found] != [r["count"] for r in data["regions"]] or segments != data["beams"]:
            raise ValueError(f"The physical model of {script} changes with the boundary")
        data["absorbers"][boundary] = absorber
    return data


def main():
    """Write, or check, the viewer data of both examples."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="Fail if the published data is stale")
    args = parser.parse_args()
    for script, folder, layers, boundaries in CASES:
        data = mesh_data(script, layers, boundaries)
        destination = ASSETS / folder / "mesh.json"
        content = json.dumps(data, allow_nan=False, separators=(",", ":")) + "\n"
        if args.check:
            if not destination.exists() or destination.read_text() != content:
                raise SystemExit(f"Stale mesh in {folder}. Run the generator without --check")
        else:
            destination.write_text(content)
        counts = ", ".join(f"{r['label']} {r['count']}" for r in data["regions"])
        layers_of = ", ".join(f"{b} {a['count'] if a else 0}" for b, a in data["absorbers"].items())
        print(f"{folder}: {counts}; absorbing bricks: {layers_of}; {len(data['beams'])} beams")


if __name__ == "__main__":
    main()
