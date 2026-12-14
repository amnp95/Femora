# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

# %% [markdown]
# # Building an embankment in four fill layers
# Use metres, kilonewtons and tonnes. Change staged to False to place
# the whole embankment after the foundation has settled.

# %%
# --8<-- [start:materials]
import femora as fm

model = fm.Model(model_name="embankment")
staged = True

foundation = model.material.nd.elastic_isotropic(
    user_name="foundation", E=30_000, nu=0.3, rho=2.0,
)
fill = model.material.nd.elastic_isotropic(
    user_name="fill", E=50_000, nu=0.3, rho=1.9,
)
# Body force per unit volume, in kN/m³.
ground_brick = model.element.brick.std(ndof=3, material=foundation, b3=-2.0 * 9.81, lumped=True)
fill_brick = model.element.brick.std(ndof=3, material=fill, b3=-1.9 * 9.81, lumped=True)
# --8<-- [end:materials]

# %% [markdown]
# ## Mesh a one-metre slice through the embankment

# %%
# --8<-- [start:mesh]
model.meshpart.volume.uniform_rectangular_grid(
    user_name="ground", element=ground_brick, region=None,
    x_min=-20, x_max=20, nx=80,
    y_min=0, y_max=1, ny=1,
    z_min=-4, z_max=0, nz=8,
)

widths = [16, 12, 8, 4]
layers = []
for i, width in enumerate(widths):
    name = f"layer_{i + 1}"
    model.meshpart.volume.uniform_rectangular_grid(
        user_name=name, element=fill_brick, region=None,
        x_min=-width / 2, x_max=width / 2, nx=2 * width,
        y_min=0, y_max=1, ny=1,
        z_min=i, z_max=i + 1, nz=2,
    )
    layers.append(name)

model.assembler.create_section(
    meshparts=["ground", *layers], num_partitions=0, merge_points=True,
)
model.assembler.assemble(merge_points=True)
# --8<-- [end:mesh]

# %% [markdown]
# ## Fix the base and impose plane strain

# %%
# --8<-- [start:constraints]
supports = model.constraint.sp
supports.fix_macro_z_min(dofs=[1, 1, 1], tol=1e-6)
supports.fix_macro_y_min(dofs=[0, 1, 0], tol=1e-6)
supports.fix_macro_y_max(dofs=[0, 1, 0], tol=1e-6)
supports.fix_macro_x_min(dofs=[1, 0, 0], tol=1e-6)
supports.fix_macro_x_max(dofs=[1, 0, 0], tol=1e-6)
# --8<-- [end:constraints]

# %% [markdown]
# ## Record each equilibrium state

# %%
# --8<-- [start:recorder]
recorder = model.recorder.vtkhdf(name="embankment", resp_types=["disp", "stress3D6"])
# --8<-- [end:recorder]

# %% [markdown]
# ## Establish foundation gravity before placing the fill

# %%
# --8<-- [start:analysis]
gravity = model.analysis.gravity(plastic=False, tolerance=1e-8)
if staged:
    activate_layer_1 = model.actions.activate(meshparts="layer_1")
    activate_layer_2 = model.actions.activate(meshparts="layer_2")
    activate_layer_3 = model.actions.activate(meshparts="layer_3")
    activate_layer_4 = model.actions.activate(meshparts="layer_4")
else:
    activate_all = model.actions.activate(meshparts=layers)

model.process.add_step(recorder, "Record displacement and stress")
model.process.add_step(gravity, "Equilibrate the foundation")

if staged:
    model.process.add_step(activate_layer_1, "Place fill layer 1")
    model.process.add_step(gravity, "Let the soil settle")

    model.process.add_step(activate_layer_2, "Place fill layer 2")
    model.process.add_step(gravity, "Let the soil settle")

    model.process.add_step(activate_layer_3, "Place fill layer 3")
    model.process.add_step(gravity, "Let the soil settle")

    model.process.add_step(activate_layer_4, "Place fill layer 4")
    model.process.add_step(gravity, "Let the soil settle")
else:
    model.process.add_step(activate_all, "Place all four fill layers")
    model.process.add_step(gravity, "Let the soil settle")

results = model.run()
# --8<-- [end:analysis]

# %% [markdown]
# ## Measure settlement caused by construction

# %%
# --8<-- [start:results]
with results.open() as response:
    ground = response.nearest_point((0, 0, 0), tolerance=1e-6)
    crest = response.nearest_point((0, 0, 4), tolerance=1e-6)
    ground_z = response.point_history("displacement", ground, component="z")
    crest_z = response.point_history("displacement", crest, component="z")

# Subtract the foundation's initial settlement. The crest starts at placement.
ground_mm = -1000 * (ground_z[-1] - ground_z[0])
crest_mm = -1000 * crest_z[-1]
print(f"Foundation settlement = {ground_mm:.3f} mm")
print(f"Crest settlement = {crest_mm:.3f} mm")
# --8<-- [end:results]
