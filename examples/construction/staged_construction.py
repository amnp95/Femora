# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

# %% [markdown]
# # Staged construction of an elastic fill
# Place four lifts on a fixed base. Use metres, kN and tonnes.

# %%
# --8<-- [start:material]
import femora as fm

model = fm.Model(model_name="staged_construction")
staged = True
lift_height = 2.0
lift_count = 4
height = lift_count * lift_height

E = 50_000.0  # kPa
nu = 0.3
density = 2.0  # tonnes/m³
unit_weight = density * 9.81  # kN/m³
soil = model.material.nd.elastic_isotropic(user_name="fill", E=E, nu=nu, rho=density)
brick = model.element.brick.std(ndof=3, material=soil, b3=-unit_weight, lumped=True)
# --8<-- [end:material]

# %% [markdown]
# ## Mesh the lifts and merge their shared nodes

# %%
# --8<-- [start:mesh]
lifts = []
for i in range(lift_count):
    name = f"lift_{i + 1}"
    model.meshpart.volume.uniform_rectangular_grid(
        user_name=name, element=brick, region=None,
        x_min=0.0, x_max=1.0, nx=1,
        y_min=0.0, y_max=1.0, ny=1,
        z_min=i * lift_height, z_max=(i + 1) * lift_height, nz=4,
    )
    lifts.append(name)

model.assembler.create_section(meshparts=lifts, num_partitions=0, merge_points=True)
model.assembler.assemble(merge_points=True)
# --8<-- [end:mesh]

# %% [markdown]
# ## Confine the soil and fix the base

# %%
# --8<-- [start:constraints]
model.constraint.mp.laminar_boundary(bounds=(0.1, height), dofs=[1, 2, 3], direction=3)
model.constraint.sp.fix_macro_z_min(dofs=[1, 1, 1], tol=1e-6)
# --8<-- [end:constraints]

# %% [markdown]
# ## Record each equilibrium state

# %%
# --8<-- [start:recorder]
recorder = model.recorder.vtkhdf(name="fill", resp_types=["disp", "stress3D6"])
# --8<-- [end:recorder]

# %% [markdown]
# ## Place the fill and let it settle

# %%
# --8<-- [start:analysis]
gravity = model.analysis.gravity(plastic=False, tolerance=1e-10)
placements = []
if staged:
    for name in lifts[1:]:
        placements.append(model.actions.activate(meshparts=name))

model.process.add_step(recorder, "Record settlement and stress")
model.process.add_step(gravity, "Equilibrate the initial fill")
for placement in placements:
    model.process.add_step(placement, "Place the next lift")
    model.process.add_step(gravity, "Equilibrate under self-weight")

results = model.run()
# --8<-- [end:analysis]

# %% [markdown]
# ## Read settlement along a vertical edge

# %%
# --8<-- [start:results]
with results.open() as response:
    elevations = sorted(set(response.mesh().points[:, 2]))
    settlement = []
    for z in elevations:
        node = response.nearest_point((0, 0, z), tolerance=1e-6)
        uz = response.point_history("displacement", node, component="z")
        settlement.append(-1000 * uz[-1])  # mm, positive downward

print(f"Surface settlement = {settlement[-1]:.3f} mm")
print(f"Maximum settlement = {max(settlement):.3f} mm")
# --8<-- [end:results]
