# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Save the four foundation-contact runs for the documentation page.

Each case of ``embedded_block_contact.py`` is run once; this script reads the
newest run of each. It writes the viewer data (the soil around the pit, the
soil in the pit, the block, each whole and cut at y = 0, and every contact node
with its normal) and the plotted responses. The normal gap of a contact is
its embedded node's displacement minus its host tetrahedron's, along the
contact normal; its normal force is the penalty stiffness times the
penetration.
"""

import argparse
import json
from pathlib import Path

import h5py
import numpy as np
import pyvista as pv


ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "website/docs/assets/examples/embedded-block-contact"
# Output directory of each case and its label, in the order of the plots.
CASES = (
    ("not_excavated_base_only", "Not excavated, base only"),
    ("not_excavated_base_and_sides", "Not excavated, base and sides"),
    ("excavated_base_only", "Excavated, base only"),
    ("excavated_base_and_sides", "Excavated, base and sides"),
)
# Contact face of each normal, host to block, as the viewer names it.
FACES = {(0, 0, 1): "Base", (1, 0, 0): "Side x-", (-1, 0, 0): "Side x+",
         (0, 1, 0): "Side y-", (0, -1, 0): "Side y+"}
KN = 1.0e8  # kN/m, the example's normal penalty stiffness
LOAD = 80.0  # kN, the example's lateral load
TOP_Z = 1.0  # m, the block's top


def newest_run(case_dir):
    """Return the newest run directory of one case.

    Args:
        case_dir: Output directory of the case.

    Returns:
        The ``femora-*`` directory written last.
    """
    runs = sorted(case_dir.glob("femora-*"), key=lambda path: path.stat().st_mtime)
    if not runs:
        raise SystemExit(f"No run in {case_dir}. Run the example with this case first")
    return runs[-1]


def read_run(run):
    """Read a run's mesh, contacts and displacement history.

    Args:
        run: Run directory holding ``model.femorax.h5`` and the VTKHDF file.

    Returns:
        The times, node coordinates and displacements in the recorder's node
        order, the brick connectivity per element group as recorder rows, and
        the contacts as (embedded row, four host rows, normal).
    """
    with h5py.File(run / "model.femorax.h5", "r") as f:
        tags = f["nodes/tags"][()]
        groups = [f["elements"][name] for name in sorted(f["elements"])]
        bricks = [g["connectivity"][()] for g in groups if g.attrs["type"] == "stdBrick"]
        contacts = [(g["connectivity"][()], g["orient"][()]) for g in groups
                    if g.attrs["type"] == "EmbeddedNodeContact"]
    with h5py.File(run / "block_contact0.vtkhdf", "r") as f:
        data = f["VTKHDF"]
        times = data["Steps/Values"][()]
        recorded = data["PointData/nodeTags"][()]
        points = data["Points"][()]
        displacement = data["PointData/displacement"][()].reshape(len(times), len(recorded), 3)
    row = {int(tag): i for i, tag in enumerate(recorded)}
    if set(row) != {int(tag) for tag in tags}:
        raise ValueError(f"The recorder of {run} does not hold every node")
    rows = np.vectorize(row.__getitem__)
    found = [(rows(c[:, 0]), rows(c[:, 1:]), n) for c, n in contacts]
    return times, points, displacement, [rows(b) for b in bricks], found


def gaps(points, displacement, contacts):
    """Compute every contact's normal gap over time.

    Args:
        points: Node coordinates in the recorder's order.
        displacement: Displacements per step and node.
        contacts: Contact groups as (embedded rows, host rows, normals).

    Returns:
        The embedded nodes' coordinates, their normals and the gaps per step
        and contact; a negative gap is a penetration.
    """
    where, normals, history = [], [], []
    for embedded, hosts, orient in contacts:
        for node, host, normal in zip(embedded, hosts, orient):
            corners = points[host]
            xi = np.linalg.solve((corners[1:] - corners[0]).T, points[node] - corners[0])
            weights = np.array([1.0 - xi.sum(), *xi])
            relative = displacement[:, node] - np.einsum("i,tij->tj", weights, displacement[:, host])
            where.append(points[node])
            normals.append(normal)
            history.append(normal @ (points[node] - weights @ corners) + relative @ normal)
    return np.array(where), np.array(normals), np.array(history).T


def skin(points, bricks):
    """Extract the exposed faces of a set of bricks.

    Args:
        points: Node coordinates.
        bricks: Brick connectivity as rows of ``points``.

    Returns:
        Surface points and quadrilateral connectivity.
    """
    cells = np.hstack([np.full((len(bricks), 1), 8), bricks]).ravel()
    grid = pv.UnstructuredGrid(cells, np.full(len(bricks), pv.CellType.HEXAHEDRON), points)
    surface = grid.extract_surface()
    faces = surface.faces.reshape(-1, 5)
    if not np.all(faces[:, 0] == 4):
        raise ValueError("Expected quadrilateral faces")
    return {"points": surface.points.astype(float).round(4).tolist(),
            "faces": faces[:, 1:].tolist()}


def whole_and_cut(points, bricks):
    """Extract the surface of a set of bricks, whole and behind the plane y = 0.

    Args:
        points: Node coordinates.
        bricks: Brick connectivity as rows of ``points``.

    Returns:
        The two surfaces, keyed ``whole`` and ``cut``.
    """
    behind = points[bricks].mean(axis=1)[:, 1] > 0.0
    return {"whole": skin(points, bricks), "cut": skin(points, bricks[behind])}


def block_motion(points, displacement):
    """Return the block top's x displacement and its tilt toward the load.

    Args:
        points: Node coordinates.
        displacement: Displacements per step and node.

    Returns:
        The mean x displacement of the top's two mid-edge nodes, and the tilt,
        the vertical displacement difference between them over their spacing.
    """
    left = int(np.argmin(np.linalg.norm(points - [-1.0, 0.0, TOP_Z], axis=1)))
    right = int(np.argmin(np.linalg.norm(points - [1.0, 0.0, TOP_Z], axis=1)))
    slide = 0.5 * (displacement[:, left, 0] + displacement[:, right, 0])
    tilt = (displacement[:, left, 2] - displacement[:, right, 2]) / 2.0
    return slide, tilt


def series(label, x, y, digits):
    """Build one line series of a page plot.

    Args:
        label: Legend label.
        x: Abscissae.
        y: Ordinates.
        digits: Decimals kept.

    Returns:
        The series as the page's plot element reads it.
    """
    return {"label": label, "kind": "line",
            "points": np.column_stack([x, y]).round(digits).tolist()}


def main():
    """Write the viewer data and the plotted responses of the four cases."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("outputs", type=Path,
                        help="The example's output directory, example_outputs/embedded_block_contact")
    args = parser.parse_args()

    viewer = {"contacts": {}}
    plots = {name: {"x": axis, "y": title, "series": []} for name, axis, title in (
        ("slide", "Time (s)", "Block top, x displacement (mm)"),
        ("tilt", "Time (s)", "Block tilt toward the load (mrad)"),
        ("base_gap", "x (m)", "Opening under the base at y = 0 (mm)"),
        ("wall_share", "Time (s)", "Lateral load on the side walls (%)"),
    )}
    plots["base_gap"]["xTicks"] = [-1.0, -0.5, 0.0, 0.5, 1.0]
    table = []
    for case, label in CASES:
        times, points, displacement, bricks, contacts = read_run(newest_run(args.outputs / case))
        where, normals, gap = gaps(points, displacement, contacts)
        soil, block = bricks
        if case == "excavated_base_only":
            viewer["soil"] = whole_and_cut(points, soil)
            viewer["block"] = whole_and_cut(points, block)
        if case == "not_excavated_base_only":
            centers = points[soil].mean(axis=1)
            in_pit = (np.abs(centers[:, 0]) < 1.0) & (np.abs(centers[:, 1]) < 1.0) & (centers[:, 2] > -1.0)
            viewer["pit"] = whole_and_cut(points, soil[in_pit])
        faces = [FACES[tuple(int(round(v)) for v in normal)] for normal in normals]
        sides = "sides" if case.endswith("sides") else "base"
        viewer["contacts"].setdefault(sides, [
            {"face": face, "point": point.round(4).tolist(), "normal": normal.round(4).tolist()}
            for face, point, normal in zip(faces, where, normals)])

        slide, tilt = block_motion(points, displacement)
        plots["slide"]["series"].append(series(label, times, 1e3 * slide, 4))
        plots["tilt"]["series"].append(series(label, times, 1e3 * tilt, 4))
        base = [i for i, normal in enumerate(normals) if normal[2] > 0.5 and abs(where[i, 1]) < 1e-6]
        base.sort(key=lambda i: where[i, 0])
        plots["base_gap"]["series"].append(
            series(label, where[base, 0], 1e3 * np.maximum(gap[-1, base], 0.0), 4))
        walls = [i for i, normal in enumerate(normals) if abs(normal[0]) > 0.5]
        # Each wall pushes the block along its normal with the penalty force;
        # the load follows the example's S-shaped ramp.
        wall_force = -(KN * np.minimum(gap[:, walls], 0.0) * normals[walls, 0]).sum(axis=1)
        later = times >= 0.1
        ramp = np.where(times <= 0.5, 2.0 * times**2, 1.0 - 2.0 * (1.0 - times) ** 2) * LOAD
        plots["wall_share"]["series"].append(
            series(label, times[later], -100.0 * wall_force[later] / ramp[later], 2))
        open_base = sum(gap[-1, i] > 0.0 for i, normal in enumerate(normals) if normal[2] > 0.5)
        table.append((label, 1e3 * slide[-1], 1e3 * tilt[-1], 1e3 * max(gap[-1, base].max(), 0.0),
                      open_base, -100.0 * wall_force[-1] / ramp[-1]))

    for name, content in (("mesh.json", viewer), ("response.json", plots)):
        (ASSETS / name).write_text(json.dumps(content, allow_nan=False, separators=(",", ":")) + "\n")
    print("case | top slide (mm) | tilt (mrad) | heel uplift (mm) | open base contacts | walls (%)")
    for label, slide, tilt, uplift, open_base, share in table:
        print(f"{label} | {slide:.3f} | {tilt:.3f} | {uplift:.3f} | {open_base} of 25 | {share:.0f}")


if __name__ == "__main__":
    main()
