# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

# %% [markdown]
# # Laterally loaded pile
# Apply a horizontal load to the pile head and find the largest bending moment.

# %%
# --8<-- [start:configuration]
import math

import femora as fm
import numpy as np
import pyvista as pv

# Use N, m, kg and s. Each soil quadrant has the same number of cells.
SOIL_BOUNDS = (-8.0, 8.0, -8.0, 8.0, -10.0, 0.0)
SOIL_DIVISIONS = (8, 8, 25)
SOIL_GRADING_RATIO = 0.8

PILE_BOTTOM = (0.0, 0.0, -10.0)
PILE_HEAD = (0.0, 0.0, 1.0)
PILE_DIAMETER = 1.0
PILE_ELEMENTS = 20
PILE_DENSITY = 2500.0
HEAD_LOAD = 1.0e6
RAMP_TIME = 1.0
FINAL_TIME = 3.0
# --8<-- [end:configuration]

# %% [markdown]
# ## Grade the soil mesh toward the pile

# %%
# --8<-- [start:soil-domain]
model = fm.Model(model_name="laterally_loaded_pile")
damping = model.damping.rayleigh(alphaM=40.0)
region = model.region.element(user_name="damped", damping=damping)
soil = model.material.nd.elastic_isotropic(
    user_name="elastic_soil", E=2.0e8, nu=0.4, rho=2100.0,
)
brick = model.element.brick.std(ndof=3, material=soil, lumped=True)

x_min, x_max, y_min, y_max, z_min, z_max = SOIL_BOUNDS
nx, ny, nz = SOIL_DIVISIONS
r = SOIL_GRADING_RATIO
soil_blocks = [
    ("soil_sw", x_min, 0.0, y_min, 0.0, r, r),
    ("soil_se", 0.0, x_max, y_min, 0.0, 1.0 / r, r),
    ("soil_nw", x_min, 0.0, 0.0, y_max, r, 1.0 / r),
    ("soil_ne", 0.0, x_max, 0.0, y_max, 1.0 / r, 1.0 / r),
]

soil_part_names = []
for name, x0, x1, y0, y1, rx, ry in soil_blocks:
    model.meshpart.volume.geometric_rectangular_grid(
        user_name=name, element=brick, region=region,
        x_min=x0, x_max=x1, y_min=y0, y_max=y1, z_min=z_min, z_max=z_max,
        nx=nx, ny=ny, nz=nz, x_ratio=rx, y_ratio=ry, z_ratio=1.0,
    )
    soil_part_names.append(name)
# --8<-- [end:soil-domain]

# %% [markdown]
# ## Build the circular pile from tip to head

# %%
# --8<-- [start:pile]
pile_radius = PILE_DIAMETER / 2.0
pile_E = 1.0e10
pile_nu = 0.3
pile_G = pile_E / (2.0 * (1.0 + pile_nu))
pile_area = math.pi * PILE_DIAMETER**2 / 4.0
pile_I = math.pi * PILE_DIAMETER**4 / 64.0
pile_J = math.pi * PILE_DIAMETER**4 / 32.0

pile_section = model.section.beam.elastic(
    user_name="pile_section",
    E=pile_E,
    A=pile_area,
    Iz=pile_I,
    Iy=pile_I,
    G=pile_G,
    J=pile_J,
)
pile_transformation = model.transformation.transformation3d(
    transf_type="PDelta",
    vecxz_x=-1.0,
    vecxz_y=0.0,
    vecxz_z=0.0,
)
pile_element = model.element.beam.disp(
    ndof=6,
    section=pile_section,
    transformation=pile_transformation,
    numIntgrPts=5,
    massDens=PILE_DENSITY * pile_area,
)
model.meshpart.line.single_line(
    user_name="pile",
    element=pile_element,
    region=region,
    x0=PILE_BOTTOM[0],
    y0=PILE_BOTTOM[1],
    z0=PILE_BOTTOM[2],
    x1=PILE_HEAD[0],
    y1=PILE_HEAD[1],
    z1=PILE_HEAD[2],
    number_of_lines=PILE_ELEMENTS,
)
# --8<-- [end:pile]


# %% [markdown]
# ## Couple and assemble the model
#
# The interface is declared before assembly because it needs to observe the
# assembled pile and soil cells while Femora resolves their coupling.

# %%
# --8<-- [start:interface-and-assembly]
pile_soil_interface = model.interface.beam_solid_interface(
    name="pile_soil_interface",
    beam_part="pile",
    solid_parts=soil_part_names,
    radius=pile_radius,
    n_peri=8,
    n_long=4,
    selection_margin=1.0,  # Include all soil cells intersected by the pile surface.
)

model.assembler.create_section(
    meshparts=soil_part_names,
    num_partitions=0,
    merge_points=True,
    tolerance=5.0e-2,
)
model.assembler.create_section(
    meshparts=["pile"],
    num_partitions=0,
    merge_points=False,
)
model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)

model.constraint.sp.fix_macro_x_min(dofs=[1, 1, 1], tol=1.0e-6)
model.constraint.sp.fix_macro_x_max(dofs=[1, 1, 1], tol=1.0e-6)
model.constraint.sp.fix_macro_y_min(dofs=[1, 1, 1], tol=1.0e-6)
model.constraint.sp.fix_macro_y_max(dofs=[1, 1, 1], tol=1.0e-6)
model.constraint.sp.fix_macro_z_min(dofs=[1, 1, 1], tol=1.0e-6)
# --8<-- [end:interface-and-assembly]


# %% [markdown]
# ## Apply the head load and record response

# %%
# --8<-- [start:loading]
pile_head_nodes = model.mask.nodes.near_point(point=PILE_HEAD, radius=1.0e-4)
if len(pile_head_nodes) != 1:
    raise RuntimeError(f"Expected one pile-head node, found {len(pile_head_nodes)}")

load_series = model.time_series.linear(factor=1.0 / RAMP_TIME)
lateral_pattern = model.pattern.plain(time_series=load_series)
lateral_pattern.add_load.node(
    node_mask=pile_head_nodes,
    values=[HEAD_LOAD, 0.0, 0.0, 0.0, 0.0, 0.0],
)
# --8<-- [end:loading]

# %% [markdown]
# ## Record displacement and member forces

# %%
# --8<-- [start:record]
recorder = model.recorder.vtkhdf(
    name="pile", file_base_name="pile.vtkhdf", resp_types=["disp", "force3D"], delta_t=0.025,
)
# --8<-- [end:record]

# %% [markdown]
# ## Ramp the load, hold it and let the motion settle

# %%
if __name__ == "__main__":
    # --8<-- [start:analysis]
    ramp = model.analysis.dynamic(final_time=RAMP_TIME, scheme="explicit")
    hold = model.actions.load_const()
    settle = model.analysis.dynamic(final_time=FINAL_TIME, scheme="explicit")
    # --8<-- [end:analysis]

    # --8<-- [start:steps]
    model.process.add_step(lateral_pattern, "Apply the horizontal head load")
    model.process.add_step(recorder, "Record displacements and member forces")
    # --8<-- [end:steps]
    # --8<-- [start:run]
    model.process.add_step(ramp, "Increase the load to 1 MN")
    model.process.add_step(hold, "Hold the load")
    model.process.add_step(settle, "Let the motion settle")

    results = model.run()
    # --8<-- [end:run]

# %% [markdown]
# ## Read the final pile profiles

# %%
if __name__ == "__main__":
    # --8<-- [start:displacement]
    with results["pile"].open() as response:
        mesh = response.mesh()
        beams = np.flatnonzero(mesh.celltypes == pv.CellType.LINE)
        ends = np.array([mesh.get_cell(int(i)).point_ids for i in beams])
        nodes = np.unique(ends)
        nodes = nodes[np.argsort(mesh.points[nodes, 2])]
        elevation = mesh.points[nodes, 2]
        ux = response.readers[0].point_frame("displacement", -1, component="x")
        displacement_mm = 1000 * ux[nodes]
    # --8<-- [end:displacement]

    # --8<-- [start:moment]
    # The pile runs upward, so the first end of each beam is its lower end.
    with results["pile"].open() as response:
        shear_x = response.readers[0].cell_frame("force3D", -1, component=0)
        moment_y = response.readers[0].cell_frame("force3D", -1, component=4)
    lower_end = mesh.points[ends[:, 0], 2]
    order = np.argsort(lower_end)
    beam_elevation = lower_end[order]
    shear_kN = shear_x[beams[order]] / 1000
    moment_kNm = np.abs(moment_y[beams[order]]) / 1000
    # --8<-- [end:moment]

    # --8<-- [start:plot]
    import matplotlib.pyplot as plt

    fig, (left, middle, right) = plt.subplots(1, 3, figsize=(11, 5), sharey=True, layout="constrained")
    left.plot(displacement_mm, elevation, "o-", markersize=4)
    left.set(xlabel="Lateral displacement (mm)", ylabel="Elevation (m)")
    middle.plot(shear_kN, beam_elevation, "o-", markersize=4)
    middle.set_xlabel("Shear force (kN)")
    right.plot(moment_kNm, beam_elevation, "o-", markersize=4)
    right.set_xlabel("Bending moment magnitude (kN m)")
    for axis in (left, middle, right):
        axis.axhline(0, color="gray", linestyle="--", linewidth=0.8)
        axis.grid(alpha=0.25)
    plt.show()
    # --8<-- [end:plot]

# %% [markdown]
# ## Create a movie (optional)
# Set make_movie to True to save the animation in the run folder.

# %%
if __name__ == "__main__":
    # --8<-- [start:movie]
    make_movie = False
    if make_movie:
        scale = 120
        soil_opacity = 1.0
        movie = results.output_dir / "pile-motion.mp4"

        with results["pile"].open() as response:
            # Expose the pile by showing only the back half of the soil.
            grid = response.mesh()
            centers = grid.cell_centers().points
            bricks = grid.celltypes == pv.CellType.HEXAHEDRON
            soil = grid.extract_cells(bricks & (centers[:, 1] > 0))
            soil_nodes = soil.point_data["vtkOriginalPointIds"]
            axis = pv.lines_from_points(grid.points[nodes])

            view = pv.Plotter(off_screen=True, window_size=(960, 640))
            view.set_background("#faf8f6")
            # Keep the same scale throughout loading to reveal small soil movements.
            soil["motion"] = np.zeros(soil.n_points)
            view.add_mesh(
                soil, scalars="motion", cmap="turbo", n_colors=12,
                clim=(0, 0.6), above_color="#64001b", opacity=soil_opacity,
                lighting=False, show_edges=True, edge_opacity=0.15,
                scalar_bar_args=dict(title="Soil displacement (mm)", n_labels=7,
                                     fmt="%.1f", color="#183948", above_label=">0.6"),
            )
            view.camera_position = [(11, -34, 7), (0, 2, -4.5), (0, 0, 1)]
            view.open_movie(str(movie), framerate=20, quality=8)
            try:
                for step, time in enumerate(response.times):
                    u = response.readers[0].point_frame("displacement", step)
                    moved = grid.points + scale * u[:, :3]
                    soil.points = moved[soil_nodes]
                    soil["motion"][:] = 1000 * np.linalg.norm(u[soil_nodes, :3], axis=1)
                    axis.points = moved[nodes]
                    view.add_mesh(axis.tube(radius=pile_radius), name="pile",
                                  color="#174768", reset_camera=False)
                    view.add_text(
                        f"{time:.2f} s     Head displacement {1000 * u[nodes[-1], 0]:.2f} mm"
                        f"     Deformation {scale}x",
                        name="status", font_size=11, color="#183948",
                    )
                    view.write_frame()
            finally:
                view.close()
        print(movie)
    # --8<-- [end:movie]
