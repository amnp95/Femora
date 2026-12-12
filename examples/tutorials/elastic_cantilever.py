# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

# %% [markdown]
# # Elastic cantilever
# Apply a downward force to a four-metre beam and find the tip displacement.

# %%
# --8<-- [start:configuration]
import femora as fm

# Use metres, newtons and pascals.
LENGTH = 4.0
TIP_LOAD = -1_000.0
ELASTIC_MODULUS = 200.0e9
AREA = 0.04
SECOND_MOMENT = 1.333333333e-4
SHEAR_MODULUS = 76.923e9
TORSIONAL_CONSTANT = 2.25e-4
STEPS = 10
# --8<-- [end:configuration]

# %% [markdown]
# ## Give each element the same section and local axes.

# %%
# --8<-- [start:model]
model = fm.Model()
section = model.section.beam.elastic(
    user_name="cantilever_section",
    E=ELASTIC_MODULUS,
    A=AREA,
    Iz=SECOND_MOMENT,
    Iy=SECOND_MOMENT,
    G=SHEAR_MODULUS,
    J=TORSIONAL_CONSTANT,
)
transformation = model.transformation.transformation3d(
    transf_type="Linear",
    vecxz_x=0.0,
    vecxz_y=0.0,
    vecxz_z=1.0,
)
beam = model.element.beam.disp(
    ndof=6,
    section=section,
    transformation=transformation,
    numIntgrPts=2,
)
# --8<-- [end:model]


# %% [markdown]
# ## Divide the member into four elements along global X.

# %%
# --8<-- [start:mesh]
model.meshpart.line.single_line(
    user_name="cantilever",
    element=beam,
    x0=0.0, y0=0.0, z0=0.0,
    x1=LENGTH, y1=0.0, z1=0.0,
    number_of_lines=4,
)
model.assembler.create_section(["cantilever"], num_partitions=0, merge_points=True)
model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
# --8<-- [end:mesh]


# %% [markdown]
# ## Clamp the left end and load the right end downward.

# %%
# --8<-- [start:load]
model.constraint.sp.fix_x(
    xCoordinate=0.0,
    dofs=[1, 1, 1, 1, 1, 1],
    tol=1.0e-9,
)
tip = model.mask.nodes.near_point(point=(LENGTH, 0.0, 0.0), radius=1.0e-9)
load = model.pattern.plain(time_series=model.time_series.linear(factor=1.0))
load.add_load.node(node_mask=tip, values=[0.0, 0.0, TIP_LOAD, 0.0, 0.0, 0.0])
# --8<-- [end:load]


# %% [markdown]
# ## Start recording before applying the load in equal increments.

# %%
# --8<-- [start:process]
recorder = model.recorder.vtkhdf(
    name="cantilever",
    resp_types=["disp"],
)
model.process.add_step(load, "The tip load")
model.process.add_step(recorder, "Record the displacements")
model.process.add_step(model.analysis.static(steps=STEPS), "Apply the load in equal steps")
# --8<-- [end:process]


# %% [markdown]
# ## Run the analysis and read the vertical displacement at the tip.

# %%
# --8<-- [start:run]
results = model.run()
# --8<-- [end:run]

# --8<-- [start:read]
with results.open() as response:
    tip_node = response.nearest_point((LENGTH, 0.0, 0.0), tolerance=1.0e-6)
    load_factor = response.times
    displacement = response.point_history("displacement", tip_node, component="z")

print(f"Tip displacement = {displacement[-1] * 1000:.3f} mm")
# --8<-- [end:read]

# %% [markdown]
# ## Compare with beam theory

# %%
# --8<-- [start:theory]
exact = TIP_LOAD * LENGTH**3 / (3.0 * ELASTIC_MODULUS * SECOND_MOMENT)
print(f"Analytical displacement = {exact * 1000:.3f} mm")
# --8<-- [end:theory]
