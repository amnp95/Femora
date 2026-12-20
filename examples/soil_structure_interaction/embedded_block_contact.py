# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

# femora-postprocess: examples/soil_structure_interaction/embedded_block_contact_postprocess.py

# %% [markdown]
# # Foundation Contact and Separation
#
# A concrete foundation block stands 1 m deep in elastic soil, connected to it
# by frictional contact. Gravity closes the contact, and a lateral load at the
# top of the block then rocks it. Set `EXCAVATED` and `SIDE_CONTACT` below to
# choose one of four cases: the soil excavated around the block or kept, and
# the contact on the base alone or on the base and the four buried sides.

# %%
# --8<-- [start:configuration]
from pathlib import Path

import femora as fm

EXCAVATED = True  # Remove the soil from the pit the block stands in.
SIDE_CONTACT = True  # Contact on the four buried sides as well as on the base.
LATERAL_LOAD = 80.0  # kN, spread over the top of the block.
LATERAL_DURATION = 1.0  # s, the rise time of the load and the length of the stage.

soil_case = "excavated" if EXCAVATED else "not_excavated"
contact_case = "base_and_sides" if SIDE_CONTACT else "base_only"
OUTPUT = Path("example_outputs/embedded_block_contact") / f"{soil_case}_{contact_case}"

model = fm.Model(model_name="embedded_block_contact")
# --8<-- [end:configuration]

# %% [markdown]
# ## Build the soil and the block

# %%
# --8<-- [start:mesh]
# Units are kN, m, tonne, and s.
soil = model.material.nd.elastic_isotropic(
    user_name="soil", E=377000.0, nu=0.3, rho=19.9 / 9.81
)
soil_element = model.element.brick.std(
    ndof=3, material=soil, b1=0.0, b2=0.0, b3=-19.9, lumped=True
)
# 0.25 m bricks, so brick faces lie on the pit's walls and floor.
soil_part = model.meshpart.volume.uniform_rectangular_grid(
    user_name="soil",
    element=soil_element,
    x_min=-2.5, x_max=2.5,
    y_min=-2.5, y_max=2.5,
    z_min=-5.0, z_max=0.0,
    nx=20, ny=20, nz=20,
)
# The pit: x and y between -1 and 1 m, z between -1 and 0 m.
if EXCAVATED:
    centers = soil_part.mesh.cell_centers().points
    in_pit = (abs(centers[:, 0]) < 1.0) & (abs(centers[:, 1]) < 1.0) & (centers[:, 2] > -1.0)
    soil_part.remove_cells(in_pit)

concrete = model.material.nd.elastic_isotropic(
    user_name="concrete", E=30.0e6, nu=0.2, rho=2.5
)
block_element = model.element.brick.std(
    ndof=3, material=concrete, b1=0.0, b2=0.0, b3=-24.525, lumped=True
)
model.meshpart.volume.uniform_rectangular_grid(
    user_name="foundation_block",
    element=block_element,
    x_min=-1.0, x_max=1.0,
    y_min=-1.0, y_max=1.0,
    z_min=-1.0, z_max=1.0,
    nx=4, ny=4, nz=4,
)
# --8<-- [end:mesh]

# %% [markdown]
# ## Connect the block to the soil

# %%
# --8<-- [start:contact]
# Without merging, the block and the soil stay two bodies.
model.assembler.create_section(
    meshparts=["soil", "foundation_block"],
    num_partitions=0,
    merge_points=False,
)

# Each filter selects a buried face by its outward block normal.
# int_type=0 updates the contact state within each step.
contact_bottom = model.interface.node_interface(
    name="block_soil_contact_bottom",
    constrained_node="foundation_block",
    retained_nodes=["soil"],
    normal_filter=[0.0, 0.0, -1.0],
    contact=True, Kn=1.0e8, Kt=1.0e8, mu=0.5, int_type=0,
)
if SIDE_CONTACT:
    contact_x_min = model.interface.node_interface(
        name="block_soil_contact_x_min",
        constrained_node="foundation_block",
        retained_nodes=["soil"],
        normal_filter=[-1.0, 0.0, 0.0],
        contact=True, Kn=1.0e8, Kt=1.0e8, mu=0.5, int_type=0,
    )
    contact_x_max = model.interface.node_interface(
        name="block_soil_contact_x_max",
        constrained_node="foundation_block",
        retained_nodes=["soil"],
        normal_filter=[1.0, 0.0, 0.0],
        contact=True, Kn=1.0e8, Kt=1.0e8, mu=0.5, int_type=0,
    )
    contact_y_min = model.interface.node_interface(
        name="block_soil_contact_y_min",
        constrained_node="foundation_block",
        retained_nodes=["soil"],
        normal_filter=[0.0, -1.0, 0.0],
        contact=True, Kn=1.0e8, Kt=1.0e8, mu=0.5, int_type=0,
    )
    contact_y_max = model.interface.node_interface(
        name="block_soil_contact_y_max",
        constrained_node="foundation_block",
        retained_nodes=["soil"],
        normal_filter=[0.0, 1.0, 0.0],
        contact=True, Kn=1.0e8, Kt=1.0e8, mu=0.5, int_type=0,
    )

model.assembler.assemble(merge_points=False, progress_callback=lambda *_: None)

model.constraint.mp.laminar_boundary(
    bounds=(-4.9, 0.0), dofs=[1, 2, 3], direction=3
)
model.constraint.sp.fix_macro_z_min(dofs=[1, 1, 1], tol=1.0e-3)
# --8<-- [end:contact]

# %% [markdown]
# ## Define the load and the recorder

# %%
# --8<-- [start:loading]
top_nodes = model.mask.nodes.by_bbox(
    xmin=-1.001, xmax=1.001,
    ymin=-1.001, ymax=1.001,
    zmin=0.999, zmax=1.001,
)
if len(top_nodes) != 25:
    raise RuntimeError(f"Expected 25 block-top nodes, found {len(top_nodes)}")

# The load rises along a smooth S-curve from 0 to 1 over LATERAL_DURATION:
# two parabolas that meet at mid-time.
ramp_dt = 0.01
ramp_values = []
for i in range(101):
    s = i * ramp_dt / LATERAL_DURATION
    if s <= 0.5:
        ramp_values.append(2.0 * s * s)
    else:
        ramp_values.append(1.0 - 2.0 * (1.0 - s) ** 2)
lateral_series = model.time_series.path(dt=ramp_dt, values=ramp_values)
lateral_pattern = model.pattern.plain(time_series=lateral_series)
lateral_pattern.add_load.node(
    node_mask=top_nodes,
    values=[LATERAL_LOAD / len(top_nodes), 0.0, 0.0],
)

response = model.recorder.vtkhdf(
    file_base_name="block_contact.vtkhdf",
    resp_types=["disp"],
    delta_t=0.01,
)
# --8<-- [end:loading]

# %% [markdown]
# ## Run the analysis

# %%
if __name__ == "__main__":
    # --8<-- [start:analysis]
    model.process.add_step(model.analysis.gravity(), "Bring the soil and the block to rest")
    model.process.add_step(response, "Record the displacements")
    model.process.add_step(lateral_pattern, "Ramp the lateral load")
    model.process.add_step(model.analysis.dynamic(final_time=LATERAL_DURATION), "Rock the block")
    # --8<-- [end:analysis]

    # --8<-- [start:run]
    results = model.run(output_dir=OUTPUT)
    # --8<-- [end:run]
