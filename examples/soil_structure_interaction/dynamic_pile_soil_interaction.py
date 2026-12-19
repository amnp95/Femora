# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

# femora-colab-input: examples/inputs/motions/ricker_surface.acc
# femora-colab-input: examples/inputs/motions/ricker_surface.time

# %% [markdown]
# # Boundary Effects in Dynamic Pile-Soil Interaction
#
# A wave pulse from below excites a pile and its head mass in a finite soil
# box. The pile sends waves back out; when they reach the edge of the box they
# either leave or return to the pile. The outer boundary is fixed faces,
# perfectly matched layers (PML) or strongly damped Rayleigh layers, and the
# pile, soil and incoming wave are the same in every case. Set `BOUNDARY`
# below to choose one.

# %%
# --8<-- [start:configuration]
import math
from pathlib import Path

import femora as fm
import numpy as np
import pyvista as pv
from femora.tools.transferFunction import TimeHistory, TransferFunction
from femora.utils.paths import motions_dir

BOUNDARY = "PML"  # Outer boundary: "Fixed", "PML" or "Rayleigh".
FINAL_TIME = 12.0  # Simulated time in seconds.
GRAVITY = 9.81
OUTPUT = Path("example_outputs/dynamic_pile_soil_interaction") / BOUNDARY.lower()
DRM_FILE = (OUTPUT / "drmload.h5drm").resolve()  # The incoming wave field, written below.
if BOUNDARY not in ("Fixed", "PML", "Rayleigh"):
    raise ValueError("Choose Fixed, PML or Rayleigh.")

model = fm.Model(model_name="dynamic_pile_soil_interaction")
# --8<-- [end:configuration]

# %% [markdown]
# ## Build the soil

# %%
# --8<-- [start:soil]
# Two undamped elastic layers; damping, where used, belongs to the absorbing
# layers only.
soft_density = 19.9e3 / GRAVITY
stiff_density = 19.1e3 / GRAVITY
soft_soil = model.material.nd.elastic_isotropic(
    user_name="soft_soil", E=2.0 * 1.3 * soft_density * 190.0**2, nu=0.3, rho=soft_density,
)
stiff_soil = model.material.nd.elastic_isotropic(
    user_name="stiff_soil", E=2.0 * 1.3 * stiff_density * 240.0**2, nu=0.3, rho=stiff_density,
)
model.meshpart.volume.uniform_rectangular_grid(
    user_name="soft_layer", element=model.element.brick.std(ndof=3, material=soft_soil),
    x_min=-8.0, x_max=8.0, y_min=-3.0, y_max=3.0, z_min=-2.0, z_max=0.0, nx=24, ny=10, nz=3,
)
model.meshpart.volume.uniform_rectangular_grid(
    user_name="stiff_layer", element=model.element.brick.std(ndof=3, material=stiff_soil),
    x_min=-8.0, x_max=8.0, y_min=-3.0, y_max=3.0, z_min=-8.0, z_max=-2.0, nx=24, ny=10, nz=9,
)
# --8<-- [end:soil]

# %% [markdown]
# ## Build the pile and its head mass

# %%
# --8<-- [start:pile]
pile_diameter = 1.0
pile_e = 1.0e10
pile_area = math.pi * pile_diameter**2 / 4.0
pile_i = math.pi * pile_diameter**4 / 64.0
pile_section = model.section.beam.elastic(
    user_name="pile_section", E=pile_e, A=pile_area, Iz=pile_i, Iy=pile_i,
    G=pile_e / (2.0 * 1.3), J=2.0 * pile_i,
)
transformation = model.transformation.transformation3d(
    transf_type="PDelta", vecxz_x=-1.0, vecxz_y=0.0, vecxz_z=0.0,
)
# The beams lump their own mass, rotary inertia included, from a density of
# 2,400 kg/m3.
pile_element = model.element.beam.disp(
    ndof=6, section=pile_section, transformation=transformation,
    numIntgrPts=5, massDens=2400.0 * pile_area,
)
model.meshpart.line.single_line(
    user_name="pile", element=pile_element,
    x0=0.0, y0=0.0, z0=-5.0, x1=0.0, y1=0.0, z1=2.0, number_of_lines=16,
)
model.interface.beam_solid_interface(
    name="pile_soil_interface", beam_part="pile", solid_parts=["soft_layer", "stiff_layer"],
    radius=pile_diameter / 2.0, n_peri=8, n_long=3,
)
model.mass.meshpart.closest_point(
    meshpart_name="pile", xyz=(0.0, 0.0, 2.0), mass_vec=(25_000.0, 0.0, 0.0), combine="override",
)
# --8<-- [end:pile]

# %% [markdown]
# ## Add the outer boundary and assemble the model

# %%
# --8<-- [start:boundary]
# PML layers attenuate the waves that enter them by their formulation, here with
# 10 % Rayleigh damping in addition; Rayleigh layers are ordinary soil with 95 %.
# The model stays in one piece (no partitions); the solver divides the work itself.
if BOUNDARY == "PML":
    model.interface.boundary.absorber(
        num_layers=3, num_partitions=0, partition_algo="kd-tree", geometry="Rectangular",
        boundary_type="PML", rayleigh_damping=0.10, match_damping=False,
    )
elif BOUNDARY == "Rayleigh":
    model.interface.boundary.absorber(
        num_layers=5, num_partitions=0, partition_algo="kd-tree", geometry="Rectangular",
        boundary_type="Rayleigh", rayleigh_damping=0.95, match_damping=False,
    )
model.assembler.create_section(meshparts=["soft_layer", "stiff_layer", "pile"])
model.assembler.assemble()
# The outer faces lie outside the absorbing layers; PML nodes carry 9 DOFs.
outer_fixity = [1] * (9 if BOUNDARY == "PML" else 3)
model.constraint.sp.fix_macro_x_min(dofs=outer_fixity, tol=1.0e-6)
model.constraint.sp.fix_macro_x_max(dofs=outer_fixity, tol=1.0e-6)
model.constraint.sp.fix_macro_y_min(dofs=outer_fixity, tol=1.0e-6)
model.constraint.sp.fix_macro_y_max(dofs=outer_fixity, tol=1.0e-6)
model.constraint.sp.fix_macro_z_min(dofs=outer_fixity, tol=1.0e-6)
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
    resp_types=["disp", "vel", "accel"], delta_t=0.005,
)
# --8<-- [end:loading]

# %% [markdown]
# ## Write the incoming wave field
#
# The target is a Ricker pulse at the ground surface. Deconvolved through the
# two soil layers it gives the incident motion, and the DRM file holds the
# free-field motion it causes on the soil box's boundary nodes.

# %%
if __name__ == "__main__":
    # --8<-- [start:drm]
    soil_box = pv.RectilinearGrid(
        np.linspace(-8.0, 8.0, 25), np.linspace(-3.0, 3.0, 11), np.linspace(-8.0, 0.0, 13),
    ).cast_to_unstructured_grid()
    surface_motion = TimeHistory.load(
        acc_file=str(motions_dir() / "ricker_surface.acc"),
        time_file=str(motions_dir() / "ricker_surface.time"),
        unit_in_g=True, gravity=GRAVITY,
    )
    transfer_function = TransferFunction(
        soil_profile=[
            {"h": 2.0, "vs": 190.0, "rho": soft_density, "damping": 0.0},
            {"h": 6.0, "vs": 240.0, "rho": stiff_density, "damping": 0.0},
        ],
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
    model.process.add_step(response, "Record the soil and the pile")
    model.process.add_step(model.analysis.dynamic(final_time=FINAL_TIME), "Shake the pile")
    # --8<-- [end:analysis]

    # --8<-- [start:run]
    results = model.run(output_dir=OUTPUT)
    # --8<-- [end:run]

# %% [markdown]
# ## Read the pile-head motion

# %%
if __name__ == "__main__":
    # --8<-- [start:response]
    with results["response"].open() as recorded:
        time = recorded.times
        head = recorded.nearest_point((0.0, 0.0, 2.0), tolerance=1.0e-6)
        head_x = recorded.point_history("displacement", head, component="x")

    late = time > 8.0
    print(f"Pile head: peak {1000 * np.abs(head_x).max():.2f} mm, "
          f"largest after 8 s {1000 * np.abs(head_x[late]).max():.3f} mm")
    # --8<-- [end:response]
