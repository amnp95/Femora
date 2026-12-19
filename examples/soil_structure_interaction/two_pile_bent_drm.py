# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

# femora-colab-input: examples/inputs/motions/ricker_surface.acc
# femora-colab-input: examples/inputs/motions/ricker_surface.time

# %% [markdown]
# # Two-Pile Bent under DRM Loading
#
# Two vertical piles (`x = -2.5 and +2.5 m`) connected by a two-segment cap beam at
# `z = 3.0 m` support a mass at the beam center. A ground-motion pulse excites
# the surrounding soil, which transfers motion to the piles through embedded
# interfaces. PML layers at the edges of the soil absorb outgoing waves.

# %%
# --8<-- [start:configuration]
import math
from pathlib import Path

import femora as fm
import numpy as np
import pyvista as pv
from femora.tools.transferFunction import TimeHistory, TransferFunction
from femora.utils.paths import motions_dir

FINAL_TIME = 4.0  # Simulated time in seconds.
GRAVITY = 9.81
OUTPUT = Path("example_outputs/two_pile_bent_drm")
DRM_FILE = (OUTPUT / "drmload.h5drm").resolve()  # The incoming wave field, written below.

model = fm.Model(model_name="two_pile_bent_drm")
# --8<-- [end:configuration]

# %% [markdown]
# ## Build the soil

# %%
# --8<-- [start:soil]
# Homogeneous, undamped elastic soil in 0.5 m bricks.
soil = model.material.nd.elastic_isotropic(user_name="soil", E=2.0e8, nu=0.4, rho=2100.0)
model.meshpart.volume.uniform_rectangular_grid(
    user_name="soil", element=model.element.brick.std(ndof=3, material=soil),
    x_min=-8.0, x_max=8.0, y_min=-3.0, y_max=3.0, z_min=-8.0, z_max=0.0, nx=32, ny=12, nz=16,
)
# --8<-- [end:soil]

# %% [markdown]
# ## Build the piles, the cap beam and the mass

# %%
# --8<-- [start:bent]
pile_diameter = 1.5
pile_e = 1.0e10
pile_area = math.pi * pile_diameter**2 / 4.0
pile_i = math.pi * pile_diameter**4 / 64.0
section = model.section.beam.elastic(
    user_name="pile_section", E=pile_e, A=pile_area, Iz=pile_i, Iy=pile_i,
    G=pile_e / (2.0 * 1.3), J=2.0 * pile_i,
)
transformation = model.transformation.transformation3d(
    transf_type="PDelta", vecxz_x=0.0, vecxz_y=1.0, vecxz_z=0.0,
)
# The piles and the cap beam share one section; the beams lump their own mass,
# rotary inertia included, from a density of 2,400 kg/m3.
beam = model.element.beam.disp(
    ndof=6, section=section, transformation=transformation,
    numIntgrPts=5, massDens=2400.0 * pile_area,
)
model.meshpart.line.single_line(
    user_name="pile_left", element=beam,
    x0=-2.5, y0=0.0, z0=-5.0, x1=-2.5, y1=0.0, z1=3.0, number_of_lines=16,
)
model.meshpart.line.single_line(
    user_name="pile_right", element=beam,
    x0=2.5, y0=0.0, z0=-5.0, x1=2.5, y1=0.0, z1=3.0, number_of_lines=16,
)
model.meshpart.line.single_line(
    user_name="cap_left", element=beam,
    x0=-2.5, y0=0.0, z0=3.0, x1=0.0, y1=0.0, z1=3.0, number_of_lines=16,
)
model.meshpart.line.single_line(
    user_name="cap_right", element=beam,
    x0=2.5, y0=0.0, z0=3.0, x1=0.0, y1=0.0, z1=3.0, number_of_lines=16,
)
# Each buried pile is tied to the soil; the parts above the ground stay free.
model.interface.beam_solid_interface(
    name="pile_soil_interface_left", beam_part="pile_left", solid_parts=["soil"],
    radius=pile_diameter / 2.0, n_peri=8, n_long=3,
)
model.interface.beam_solid_interface(
    name="pile_soil_interface_right", beam_part="pile_right", solid_parts=["soil"],
    radius=pile_diameter / 2.0, n_peri=8, n_long=3,
)
model.mass.meshpart.closest_point(
    meshpart_name="cap_left", xyz=(0.0, 0.0, 3.0), mass_vec=(25_000.0, 0.0, 0.0), combine="override",
)
# --8<-- [end:bent]

# %% [markdown]
# ## Add the PML and assemble the model

# %%
# --8<-- [start:boundary]
# Four PML layers around the sides and base, with 5 % supplementary Rayleigh
# damping. The model stays in one piece; the solver divides the work itself.
model.interface.boundary.absorber(
    num_layers=4, num_partitions=0, partition_algo="kd-tree", geometry="Rectangular",
    boundary_type="PML", rayleigh_damping=0.05, match_damping=False,
)
model.assembler.create_section(meshparts=["soil", "pile_left", "pile_right", "cap_left", "cap_right"])
model.assembler.assemble()
# PML nodes carry 9 DOFs; their outer faces are fixed and the ground stays free.
model.constraint.sp.fix_macro_x_min(dofs=[1] * 9, tol=1.0e-6)
model.constraint.sp.fix_macro_x_max(dofs=[1] * 9, tol=1.0e-6)
model.constraint.sp.fix_macro_y_min(dofs=[1] * 9, tol=1.0e-6)
model.constraint.sp.fix_macro_y_max(dofs=[1] * 9, tol=1.0e-6)
model.constraint.sp.fix_macro_z_min(dofs=[1] * 9, tol=1.0e-6)
# --8<-- [end:boundary]

# %% [markdown]
# ## Apply the wave field and record the response

# %%
# --8<-- [start:loading]
wave = model.pattern.h5drm(
    filepath=DRM_FILE.as_posix(), factor=1.0, crd_scale=1.0, distance_tolerance=0.01,
    do_coordinate_transformation=1,
    transform_matrix=[1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0], origin=[0.0, 0.0, 0.0],
)
response = model.recorder.vtkhdf(
    name="response", file_base_name="response.vtkhdf",
    resp_types=["disp", "vel", "accel", "force3D"], delta_t=0.005,
)
# --8<-- [end:loading]

# %% [markdown]
# ## Write the incoming wave field
#
# The target is a Ricker pulse at the ground surface. Deconvolved through the
# soil it gives the incident motion, and the DRM file holds the free-field
# motion it causes on the soil box's boundary nodes.

# %%
if __name__ == "__main__":
    # --8<-- [start:drm]
    soil_box = pv.RectilinearGrid(
        np.linspace(-8.0, 8.0, 33), np.linspace(-3.0, 3.0, 13), np.linspace(-8.0, 0.0, 17),
    ).cast_to_unstructured_grid()
    surface_motion = TimeHistory.load(
        acc_file=str(motions_dir() / "ricker_surface.acc"),
        time_file=str(motions_dir() / "ricker_surface.time"),
        unit_in_g=True, gravity=GRAVITY,
    )
    shear_wave_velocity = math.sqrt(2.0e8 / (2.0 * 1.4) / 2100.0)
    transfer_function = TransferFunction(
        soil_profile=[{"h": 8.0, "vs": shear_wave_velocity, "rho": 2100.0, "damping": 0.0}],
        rock={"vs": 8000.0, "rho": 2000.0, "damping": 0.0},
        f_max=180.0,
    )
    incident_motion, _, _ = transfer_function.deconvolve(surface_motion, return_all=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    transfer_function.createDRM(
        soil_box, props={"shape": "box"}, time_history=incident_motion, filename=str(DRM_FILE),
    )
    # --8<-- [end:drm]

# %% [markdown]
# ## Run the analysis

# %%
if __name__ == "__main__":
    # --8<-- [start:analysis]
    model.process.add_step(wave, "Apply the DRM wave field")
    model.process.add_step(response, "Record the soil and the bent")
    model.process.add_step(model.analysis.dynamic(final_time=FINAL_TIME), "Shake the bent")
    # --8<-- [end:analysis]

    # --8<-- [start:run]
    results = model.run(output_dir=OUTPUT)
    # --8<-- [end:run]

# %% [markdown]
# ## Read the bent's motion

# %%
if __name__ == "__main__":
    # --8<-- [start:response]
    with results["response"].open() as recorded:
        left_head = recorded.nearest_point((-2.5, 0.0, 3.0), tolerance=1.0e-6)
        left_x = recorded.point_history("displacement", left_head, component="x")
        centre = recorded.nearest_point((0.0, 0.0, 3.0), tolerance=1.0e-6)
        centre_x = recorded.point_history("displacement", centre, component="x")
        right_head = recorded.nearest_point((2.5, 0.0, 3.0), tolerance=1.0e-6)
        right_x = recorded.point_history("displacement", right_head, component="x")

    print(f"Left pile head: peak x displacement {1000 * np.abs(left_x).max():.2f} mm")
    print(f"Beam centre: peak x displacement {1000 * np.abs(centre_x).max():.2f} mm")
    print(f"Right pile head: peak x displacement {1000 * np.abs(right_x).max():.2f} mm")
    # --8<-- [end:response]
