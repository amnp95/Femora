# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

# %% [markdown]
# # Cyclic loading of steel
# Pull and compress a steel bar, then read its stress–strain loop.

# %%

# --8<-- [start:steel]
import femora as fm
import pyvista as pv

# Use N, mm and MPa.
LENGTH = 1000.0
AREA = 100.0
model = fm.Model()
steel = model.material.uniaxial.steel02(
    user_name="steel", Fy=350.0, E0=200_000.0, b=0.02,
)
section = model.section.fiber.section(user_name="bar", GJ=1.08e8)
section.add_fiber(y_loc=0.0, z_loc=0.0, area=AREA, material=steel)
bar = model.element.beam.truss(ndof=3, section=section)
# --8<-- [end:steel]

# %% [markdown]
# ## Restrain the bar

# %%
# --8<-- [start:mesh]
# Leave only the axial displacement at the right end free.
line = pv.Line((0.0, 0.0, 0.0), (LENGTH, 0.0, 0.0), resolution=1)
model.meshpart.general.external_mesh(user_name="specimen", element=bar, mesh=line)
model.assembler.create_section(["specimen"], num_partitions=0)
model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
model.constraint.sp.fix_x(xCoordinate=0.0, dofs=[1, 1, 1])
model.constraint.sp.fix_x(xCoordinate=LENGTH, dofs=[0, 1, 1])
tip = model.mask.nodes.near_point(point=(LENGTH, 0.0, 0.0), radius=1e-6)
# --8<-- [end:mesh]

# %% [markdown]
# ## Reverse the load

# %%
# --8<-- [start:cycle]
recorder = model.recorder.vtkhdf(name="bar", resp_types=["disp", "force3D"])
model.process.add_step(recorder, "Record displacement and end forces")

# Each static stage holds its final force while the next ramp adds the change.
targets = [0, 36_000, -36_000, 36_000, 0]
for start, end in zip(targets, targets[1:]):
    change = end - start
    ramp = model.pattern.plain(time_series=model.time_series.linear())
    ramp.add_load.node(node_mask=tip, values=[change, 0.0, 0.0])
    model.process.add_step(model.actions.set_time(0.0), "Restart the load factor")
    model.process.add_step(ramp, f"Change the load by {change} N")
    stage = model.analysis.static(steps=abs(change) // 100)
    model.process.add_step(stage, f"Reach {end} N")

results = model.run()
# --8<-- [end:cycle]

# %% [markdown]
# ## Read the stress and strain

# %%
# --8<-- [start:response]
with results.open() as response:
    node = response.nearest_point((LENGTH, 0.0, 0.0), tolerance=1e-6)
    extension = response.point_history("displacement", node, component="x")
    end_forces = response.cell_history("force3D", 0)

strain = extension / LENGTH
stress = -end_forces[:, 0] / AREA
print(f"Residual strain = {100 * strain[-1]:.3f}%")
# --8<-- [end:response]
