"""Render the two-pile bent's response to the DRM wave as a 3D movie.

The run takes about a minute on a GPU and longer on CPU threads, so this script
reads a finished run instead of running the example. Run the example once, then:

    python scripts/two_pile_bent_movie.py example_outputs/two_pile_bent_drm

The newest run below the given folder is read. The movie shows the back half of
the physical soil, cut at y = 0 and colored by its x displacement, with the piles,
the beam and the mass, all deformed at one exaggerated scale. The PML is left out.
"""

import argparse
from pathlib import Path

import numpy as np
import pyvista as pv

from two_pile_bent_plots import newest_run


ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "website/docs/assets/examples/two-pile-bent-drm/bent-motion.mp4"
SOIL_BOX = ((-8.0, 8.0), (-3.0, 3.0), (-8.0, 0.0))  # The physical soil, without the PML.
PILE_RADIUS = 0.375
MASS_POSITION = (0.0, 0.0, 3.0)
SCALE = 150.0  # Exaggeration of every displacement.
LIMIT = 5.0  # Color range of the soil's x displacement, mm.
FPS = 30
BACKGROUND = "#fbf8f6"
INK = "#342b27"
MEMBERS = "#23758b"


def main():
    """Read the run and write the movie."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("runs", type=Path, nargs="?", default=Path("example_outputs/two_pile_bent_drm"),
                        help="Folder holding the example's runs")
    parser.add_argument("--output", type=Path, default=DESTINATION, help="Movie file to write")
    args = parser.parse_args()

    with newest_run(args.runs)["response"].open() as recorded:
        grid = recorded.mesh()
        times = np.asarray(recorded.times)
        centers = grid.cell_centers().points
        inside = np.all([(centers[:, axis] > low) & (centers[:, axis] < high)
                         for axis, (low, high) in enumerate(SOIL_BOX)], axis=0)
        # The back half of the physical soil exposes the piles on the cut face y = 0.
        soil = grid.extract_cells((grid.celltypes == pv.CellType.HEXAHEDRON) & inside & (centers[:, 1] > 0.0))
        soil_nodes = np.asarray(soil["vtkOriginalPointIds"])
        # The beam elements form one chain, from one pile's tip over the beam to the other's: one smooth tube.
        neighbours = {}
        for cell in np.flatnonzero(grid.celltypes == pv.CellType.LINE):
            first, second = grid.get_cell(int(cell)).point_ids
            neighbours.setdefault(first, []).append(second)
            neighbours.setdefault(second, []).append(first)
        if any(len(near) > 2 for near in neighbours.values()):
            raise ValueError("Expected the piles and the beam to form one chain of elements")
        chain = [next(node for node, near in neighbours.items() if len(near) == 1)]
        while len(chain) < len(neighbours):
            chain.append(next(node for node in neighbours[chain[-1]] if node not in chain[-2:]))
        bent_nodes = np.array(chain)
        bent = pv.PolyData(grid.points[bent_nodes], lines=[len(chain), *range(len(chain))])
        mass = recorded.nearest_point(MASS_POSITION, tolerance=1.0e-6).index

        view = pv.Plotter(off_screen=True, window_size=(960, 640))
        view.set_background(BACKGROUND)
        soil["x displacement"] = np.zeros(soil.n_points)
        view.add_mesh(
            soil, scalars="x displacement", cmap="RdBu_r", clim=(-LIMIT, LIMIT), lighting=False,
            show_edges=True, edge_opacity=0.15,
            scalar_bar_args=dict(title="Soil x displacement (mm)", n_labels=5, fmt="%.1f", color=INK),
        )
        view.camera_position = [(-9.0, -30.0, 9.0), (0.0, 1.0, -2.0), (0.0, 0.0, 1.0)]
        view.open_movie(str(args.output), framerate=FPS, quality=6)
        try:
            for step, time in enumerate(times):
                u = recorded.readers[0].point_frame("displacement", step)[:, :3]
                moved = grid.points + SCALE * u
                soil.points = moved[soil_nodes]
                soil["x displacement"][:] = 1000.0 * u[soil_nodes, 0]
                bent.points = moved[bent_nodes]
                view.add_mesh(bent.tube(radius=PILE_RADIUS), name="bent", color=MEMBERS, reset_camera=False)
                view.add_mesh(pv.Sphere(radius=1.6 * PILE_RADIUS, center=moved[mass]), name="mass",
                              color=INK, reset_camera=False)
                view.add_text(f"t = {time:.2f} s     Beam centre x {1000.0 * u[mass, 0]:+.2f} mm"
                              f"     Displacements × {SCALE:.0f}", name="status", position=(16, 606),
                              font_size=11, color=INK)
                view.write_frame()
        finally:
            view.close()
    print(f"Wrote {args.output} ({len(times)} frames, {args.output.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
