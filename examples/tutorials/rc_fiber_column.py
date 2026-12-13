# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

# %% [markdown]
# # Reinforced-concrete fiber column
# Keep a 1,000 kN compression force on a cantilever and reverse the lateral load.
# Use metres, kN and kPa throughout.

# %%
# --8<-- [start:materials]
import femora as fm

model = fm.Model(model_name="rc_fiber_column")

core = model.material.uniaxial.concrete02(
    user_name="core", fc=-39_000, epsc0=-0.004, fcu=-33_000,
    epscu=-0.030, rat=0.1, ft=3900, Ets=975_000,
)
cover = model.material.uniaxial.concrete02(
    user_name="cover", fc=-30_000, epsc0=-0.002, fcu=-6000,
    epscu=-0.006, rat=0.1, ft=3000, Ets=1_500_000,
)
steel = model.material.uniaxial.steel01(
    user_name="bars", Fy=420_000, E0=200_000_000, b=0.01,
)
# --8<-- [end:materials]

# %% [markdown]
# ## Divide the cross section into fibers

# %%
# --8<-- [start:section]
h = 0.25  # Half the section width (m)
c = h - 0.05  # Half the core width (m)
bar_area = 490e-6  # Area of one bar (m²)
section = model.section.fiber.section(user_name="rc_column", GJ=106_000)

# Each patch runs from its lower left to its upper right corner in (y, z).
section.add_rectangular_patch(core, 8, 8, -c, -c, c, c)
section.add_rectangular_patch(cover, 8, 1, -h, c, h, h)
section.add_rectangular_patch(cover, 8, 1, -h, -h, h, -c)
section.add_rectangular_patch(cover, 1, 6, -h, -c, -c, c)
section.add_rectangular_patch(cover, 1, 6, c, -c, h, c)

# Four bars along each of two opposite faces.
section.add_straight_layer(steel, 4, bar_area, -c, c, c, c)
section.add_straight_layer(steel, 4, bar_area, -c, -c, c, -c)
# --8<-- [end:section]

# %% [markdown]
# ## Build the cantilever

# %%
# --8<-- [start:column]
height = 3.0
axes = model.transformation.transformation3d(
    transf_type="PDelta", vecxz_x=1.0, vecxz_y=0.0, vecxz_z=0.0,
)
column = model.element.beam.force(
    ndof=6, section=section, transformation=axes,
    numIntgrPts=5, maxIters=30, tol=1e-16,
)
model.meshpart.line.single_line(
    user_name="column", element=column, number_of_lines=3,
    x0=0.0, y0=0.0, z0=0.0, x1=0.0, y1=0.0, z1=height,
)
model.assembler.create_section(["column"], num_partitions=0, merge_points=True)
model.assembler.assemble(merge_points=True)
model.constraint.sp.fix_z(zCoordinate=0.0, dofs=[1, 1, 1, 1, 1, 1], tol=1e-9)
top = model.mask.nodes.near_point(point=(0.0, 0.0, height), radius=1e-9)
# --8<-- [end:column]

# %% [markdown]
# ## Apply compression and reverse the lateral force

# %%
# --8<-- [start:loads]
axial = model.pattern.plain(time_series=model.time_series.linear())
axial.add_load.node(node_mask=top, values=[0, 0, -1000, 0, 0, 0])

targets = [0, 50, -50, 110, -110, 0]  # kN
ramps = []
for start, end in zip(targets, targets[1:]):
    ramp = model.pattern.plain(time_series=model.time_series.linear())
    ramp.add_load.node(node_mask=top, values=[end - start, 0, 0, 0, 0, 0])
    ramps.append(ramp)
# --8<-- [end:loads]

# %% [markdown]
# ## Record the response and run the stages

# %%
# --8<-- [start:analysis]
recorder = model.recorder.vtkhdf(name="column", resp_types=["disp", "force3D"])
gravity = model.analysis.gravity(tolerance=1e-10)
stages = []
for start, end in zip(targets, targets[1:]):
    steps = round(abs(end - start) / 5)  # 5 kN per step
    stages.append(model.analysis.static(steps=steps))

model.process.add_step(axial, "Apply compression")
model.process.add_step(gravity, "Hold the axial load")
model.process.add_step(recorder, "Record the lateral response")
for ramp, stage, target in zip(ramps, stages, targets[1:]):
    model.process.add_step(model.actions.set_time(0.0), "Restart the load factor")
    model.process.add_step(ramp, "Apply the lateral force increment")
    model.process.add_step(stage, f"Reach {target} kN")

results = model.run()
# --8<-- [end:analysis]

# %% [markdown]
# ## Read the lateral response

# %%
# --8<-- [start:results]
with results.open() as response:
    tip = response.nearest_point((0, 0, height), tolerance=1e-6)
    displacement = response.point_history("displacement", tip, component="x")
    base = response.mesh(0).cell_centers().points[:, 2].argmin()
    forces = response.cell_history("force3D", int(base))

tip_mm = 1000 * displacement
shear = -forces[:, 0]
print(f"Peak displacement = {abs(tip_mm).max():.2f} mm")
print(f"Residual displacement = {tip_mm[-1]:.2f} mm")
# --8<-- [end:results]
