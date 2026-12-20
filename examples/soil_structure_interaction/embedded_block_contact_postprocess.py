"""Render the four foundation-contact cases side by side as a movie."""

from pathlib import Path

import numpy as np
import pyvista as pv

import femora as fm


OUTPUT_DIR = Path("example_outputs/embedded_block_contact")
MOVIE = OUTPUT_DIR / "block_contact_cases.mp4"
DEFORMATION_SCALE = 300.0

# Each case's output directory and its panel title. Run the model script once
# per case first.
CASES = [
    ("not_excavated_base_only", "Not excavated, base only"),
    ("not_excavated_base_and_sides", "Not excavated, base and sides"),
    ("excavated_base_only", "Excavated, base only"),
    ("excavated_base_and_sides", "Excavated, base and sides"),
]

# Read every case's mesh and displacement history from its newest run.
cases = []
for folder, title in CASES:
    run = max((OUTPUT_DIR / folder).glob("femora-*"), key=lambda path: path.stat().st_mtime)
    with fm.results.open(str(run / "block_contact*.vtkhdf")) as results:
        mesh = results.mesh(copy=True)
        frames = []
        for step in range(results.number_of_steps):
            frames.append(results.readers[0].point_frame("displacement", step)[:, :3])
        times = np.asarray(results.times)
    cases.append((title, mesh, frames, times))

plotter = pv.Plotter(shape=(2, 2), off_screen=True, window_size=(1600, 1088))
panels = []
for index, (title, mesh, frames, times) in enumerate(cases):
    # The block's bricks are 0.5 m, the soil's 0.25 m. Keep one brick of each
    # body behind the section plane y = 0: the section through the contact.
    volumes = mesh.compute_cell_sizes()["Volume"]
    centers = mesh.cell_centers().points
    block = mesh.extract_cells((volumes > 0.1) & (centers[:, 1] > 0.0) & (centers[:, 1] < 0.5))
    soil = mesh.extract_cells(
        (volumes < 0.1) & (centers[:, 2] > -2.6) & (centers[:, 1] > 0.0) & (centers[:, 1] < 0.25)
    )
    block_ids = np.asarray(block.point_data["vtkOriginalPointIds"], dtype=int)
    soil_ids = np.asarray(soil.point_data["vtkOriginalPointIds"], dtype=int)

    plotter.subplot(index // 2, index % 2)
    plotter.add_mesh(soil, color="#d2bd96", show_edges=False)
    plotter.add_mesh(soil, style="wireframe", color="#665845", line_width=1.0)
    plotter.add_mesh(block.copy(deep=True), style="wireframe", color="#77716a",
                     opacity=0.5, line_width=1.0)
    plotter.add_mesh(block, color="#8c949c", show_edges=True, edge_color="#3c4349",
                     line_width=1.2)
    plotter.add_mesh(pv.Arrow(start=(-2.2, -0.05, 0.6), direction=(1.0, 0.0, 0.0), scale=1.0,
                              tip_length=0.14, tip_radius=0.06, shaft_radius=0.022),
                     color="#2f6f8f")
    plotter.set_background("#f4f1e8")
    plotter.enable_parallel_projection()
    plotter.view_xz()
    plotter.reset_camera()
    plotter.camera.zoom(1.25)
    plotter.add_text(title, font_size=13, color="#2d2925")
    # Draw the block a little in front of the soil where the two overlap.
    points = mesh.points.copy()
    in_front = points.copy()
    in_front[:, 1] -= 0.02
    panels.append((points, in_front, block, block_ids, soil, soil_ids))

# Every case records the same times.
title, mesh, frames, times = cases[0]
plotter.open_movie(str(MOVIE), framerate=25, quality=8)
try:
    for step in range(len(times)):
        for index, (points, in_front, block, block_ids, soil, soil_ids) in enumerate(panels):
            motion = DEFORMATION_SCALE * cases[index][2][step]
            block.points = (in_front + motion)[block_ids]
            soil.points = (points + motion)[soil_ids]
        plotter.subplot(1, 1)
        plotter.add_text(
            f"Time {times[step]:.2f} s | {DEFORMATION_SCALE:g}x deformation",
            name="status", position="lower_right", font_size=12, color="#2d2925",
        )
        plotter.write_frame()
finally:
    plotter.close()

print(f"Created {MOVIE}")
