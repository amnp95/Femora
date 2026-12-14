# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

# %% [markdown]
# # Introducing seismic waves with DRM
# Predict the surface motion of a uniform soil layer, then check the
# acceleration at the center of a three-dimensional box of the same soil.

# %%
# --8<-- [start:soil]
from pathlib import Path

import femora as fm
import numpy as np
from femora.tools.transferFunction import TimeHistory, TransferFunction
from femora.utils.paths import motions_dir

model = fm.Model(model_name="drm_box")
E = 200e6  # Pa
nu = 0.4
rho = 2100.0  # kg/m³
depth = 8.0  # m

soil = model.material.nd.elastic_isotropic(user_name="soil", E=E, nu=nu, rho=rho)
brick = model.element.brick.ssp(ndof=3, material=soil)
# --8<-- [end:soil]

# %% [markdown]
# ## Mesh the soil box

# %%
# --8<-- [start:mesh]
model.meshpart.volume.uniform_rectangular_grid(
    user_name="soil", element=brick,
    x_min=-5, x_max=5, nx=20,
    y_min=-2, y_max=2, ny=8,
    z_min=-depth, z_max=0, nz=16,
)
model.assembler.create_section(meshparts=["soil"], num_partitions=0, merge_points=True)
model.assembler.assemble(merge_points=True)
# --8<-- [end:mesh]

# %% [markdown]
# ## Fix the outer faces and leave the top open

# %%
# --8<-- [start:constraints]
supports = model.constraint.sp
fixed = [1, 1, 1]
supports.fix_macro_x_min(dofs=fixed, tol=1e-6)
supports.fix_macro_x_max(dofs=fixed, tol=1e-6)
supports.fix_macro_y_min(dofs=fixed, tol=1e-6)
supports.fix_macro_y_max(dofs=fixed, tol=1e-6)
supports.fix_macro_z_min(dofs=fixed, tol=1e-6)
# --8<-- [end:constraints]

# %% [markdown]
# ## Find the incoming wave that produces the surface pulse

# %%
# --8<-- [start:motion]
motions = motions_dir()
time = np.loadtxt(motions / "ricker_surface.time")
pulse = np.loadtxt(motions / "ricker_surface.acc")
surface = TimeHistory(time, pulse, unit_in_g=True)

vs = np.sqrt(E / (2 * (1 + nu) * rho))
transfer = TransferFunction(
    soil_profile=[{"h": depth, "vs": vs, "rho": rho, "damping": 0.0}],
    rock={"vs": 8000.0, "rho": 2000.0, "damping": 0.0},
    f_max=180.0,
)
incoming = transfer.deconvolve(surface)
incident = TimeHistory(incoming.time, 9.81 * incoming.acceleration, unit_in_g=False)
# --8<-- [end:motion]

# %% [markdown]
# ## Apply the incoming wave through the DRM layer

# %%
# --8<-- [start:loading]
drm_file = Path("free_field.h5drm").resolve()
transfer.createDRM(
    model.assembled_mesh, props={"shape": "box"},
    time_history=incident, filename=str(drm_file),
)
drm = model.pattern.h5drm(
    filepath=str(drm_file), factor=1.0, crd_scale=1.0, distance_tolerance=0.01,
    do_coordinate_transformation=1,
    transform_matrix=[1, 0, 0, 0, 1, 0, 0, 0, 1], origin=[0, 0, 0],
)
# --8<-- [end:loading]

# %% [markdown]
# ## Record motion throughout the box

# %%
# --8<-- [start:recorder]
recorder = model.recorder.vtkhdf(name="box", resp_types=["disp", "accel"], delta_t=0.002)
# --8<-- [end:recorder]

# %% [markdown]
# ## Run the dynamic analysis

# %%
# --8<-- [start:analysis]
wave = model.analysis.dynamic(final_time=0.4, scheme="implicit", dt=0.001)

model.process.add_step(drm, "Apply the incoming wave")
model.process.add_step(recorder, "Record the soil motion")
model.process.add_step(wave, "Propagate the wave")
results = model.run()
# --8<-- [end:analysis]

# %% [markdown]
# ## Check the horizontal acceleration at the surface center

# %%
# --8<-- [start:results]
with results.open() as response:
    center = response.nearest_point((0, 0, 0), tolerance=1e-6)
    times = np.asarray(response.times)
    acceleration = np.asarray(response.point_history("acceleration", center, component="x"))

peak = np.argmax(np.abs(acceleration))
print(f"Peak acceleration: {acceleration[peak]:.2f} m/s² at {times[peak]:.3f} s")
# --8<-- [end:results]
