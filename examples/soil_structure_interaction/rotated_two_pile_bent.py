# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

# femora-colab-input: examples/inputs/motions/CFG2_ax_base_02g_avg.acc
# femora-colab-input: examples/inputs/validation/rotated_two_pile_bent/selected_experiment_processed.h5

# %% [markdown]
# # Rotated Two-Pile Bent under Uniform Excitation
#
# Two hollow fiber-section piles (x = +/-3.809 m) support a solid aluminum cap,
# embedded in a 30 m by 30 m nonlinear soil domain. The upper 1 m of each pile
# is intentionally uncoupled from the soil, matching the validation model.
# A staged base acceleration record excites the whole model uniformly in
# global x. The piles-plus-cap assembly is rotated about global z by
# 0, 30, 60, or 90 degrees; each angle is an independent case. Set `ANGLE`
# below to choose one.

# %%
# --8<-- [start:configuration]
import math
from pathlib import Path

import femora as fm
import h5py
import numpy as np
import pyvista as pv
from femora.utils.paths import motions_dir

# The thesis input is in g; the model below uses m, N, kg, and s.
ANGLE = 0  # Bent orientation in degrees: 0, 30, 60 or 90.
FINAL_TIME = 50.0  # Duration of the recorded motion to simulate in seconds.
GRAVITY = 9.81
MOTION_FILE = motions_dir() / "CFG2_ax_base_02g_avg.acc"
MOTION_DT = 0.0127
EXPERIMENT_FILE = (
    motions_dir().parent / "validation/rotated_two_pile_bent/selected_experiment_processed.h5"
)
OUTPUT = Path("example_outputs/rotated_two_pile_bent") / f"angle_{ANGLE:03d}"
if ANGLE not in (0, 30, 60, 90):
    raise ValueError("Choose 0, 30, 60 or 90 degrees.")

model = fm.Model(model_name="rotated_two_pile_bent")
# --8<-- [end:configuration]

# %% [markdown]
# ## Build the soil domain

# %%
# --8<-- [start:soil]
# All three mesh layers use the same nonlinear soil; the split at -1 m
# controls interface coupling, not material assignment.
soil_density = 1660.0  # 1.66 tonne/m3 in the source model
nonlinear_material = model.material.nd.pressure_depend_multi_yield(
    user_name="nonlinear_soil",
    nd=3,
    rho=soil_density,
    refShearModul=3.81e7,
    refBulkModul=6.48e7,
    frictionAng=28.8,
    peakShearStra=0.161,
    refPress=80000.0,
    pressDependCoe=0.752,
    PTAng=27.5,
    contrac=0.116,
    dilat1=0.295,
    dilat2=2.83,
    liquefac1=5000.0,
    liquefac2=0.003,
    liquefac3=1.0,
    noYieldSurf=10,
    pa=101000.0,
    c=216.0,
)
soil_damping = model.damping.uniform(dampingRatio=0.0547, freql=0.541, freq2=8.46)
soil_region = model.region.element(damping=soil_damping)
soil_element = model.element.brick.std(
    ndof=3, material=nonlinear_material,
    b1=0.0, b2=0.0, b3=-soil_density * GRAVITY,
    lumped=True,
)
# The top layer stays in the model but is excluded from pile coupling.
model.meshpart.volume.uniform_rectangular_grid(
    user_name="soil_grid_1", element=soil_element, region=soil_region,
    x_min=-15.0, x_max=15.0, y_min=-15.0, y_max=15.0,
    z_min=-28.0, z_max=-14.3, nx=30, ny=30, nz=7,
)
model.meshpart.volume.uniform_rectangular_grid(
    user_name="soil_grid_2", element=soil_element, region=soil_region,
    x_min=-15.0, x_max=15.0, y_min=-15.0, y_max=15.0,
    z_min=-14.3, z_max=-1.0, nx=30, ny=30, nz=13,
)
model.meshpart.volume.uniform_rectangular_grid(
    user_name="soil_grid_3", element=soil_element, region=soil_region,
    x_min=-15.0, x_max=15.0, y_min=-15.0, y_max=15.0,
    z_min=-1.0, z_max=0.0, nx=30, ny=30, nz=1,
)
# --8<-- [end:soil]

# %% [markdown]
# ## Build the two piles

# %%
# --8<-- [start:piles]
aluminum_e = 6.89e10
aluminum_nu = 0.33
aluminum_density = 2700.0
pile_inner_radius, pile_outer_radius = 0.449072, 0.4953
cap_base_z = 3.9
cap_top_z = 7.28
model.material.uniaxial.steel01(
    user_name="Aluminum",
    Fy=2.55e8 if ANGLE in (0, 90) else 1.3e8,
    E0=aluminum_e, b=0.000001,
)
alum_g = aluminum_e / (2.0 * (1.0 + aluminum_nu))
pile_area = math.pi * (pile_outer_radius**2 - pile_inner_radius**2)
pile_i = math.pi * (pile_outer_radius**4 - pile_inner_radius**4) / 4.0
pile_section = model.section.fiber.section(
    user_name="pile_section", GJ=alum_g * 2.0 * pile_i,
)
pile_section.add_circular_patch(
    material="Aluminum",
    int_rad=pile_inner_radius,
    ext_rad=pile_outer_radius,
    num_subdiv_circ=48,
    num_subdiv_rad=4,
    y_center=0.0,
    z_center=0.0,
    start_ang=0.0,
    end_ang=360.0,
)

# Keep the thesis transformation vector fixed in global coordinates.
transformation = model.transformation.transformation3d(
    transf_type="PDelta",
    vecxz_x=-1.0,
    vecxz_y=0.0,
    vecxz_z=0.0,
)
# Each beam lumps its mass, rotary inertia included, from its mass per
# length: aluminum below the ground, 0.909 tonne/m above it.
embedded_pile = model.element.beam.disp(
    ndof=6, section=pile_section, transformation=transformation,
    numIntgrPts=5, massDens=aluminum_density * pile_area,
)
upper_pile = model.element.beam.disp(
    ndof=6, section=pile_section, transformation=transformation,
    numIntgrPts=5, massDens=909.0,
)
structure_damping = model.damping.uniform(
    dampingRatio=0.06, freql=0.5, freq2=15.0,
)
structure_region = model.region.element(damping=structure_damping)
# Below -1 m each beam spans one soil element layer, so the pile nodes lie on
# the layer faces. The beam from -1 m to the ground is not coupled to the soil.
left_soil = model.meshpart.line.single_line(
    user_name="pile_left_soil", element=embedded_pile, region=structure_region,
    x0=-3.809, y0=0.0, z0=-14.3, x1=-3.809, y1=0.0, z1=-1.0,
    number_of_lines=13,
)
left_top = model.meshpart.line.single_line(
    user_name="pile_left_top", element=embedded_pile, region=structure_region,
    x0=-3.809, y0=0.0, z0=-1.0, x1=-3.809, y1=0.0, z1=0.0,
    number_of_lines=1,
)
left_free = model.meshpart.line.single_line(
    user_name="pile_left_free", element=upper_pile, region=structure_region,
    x0=-3.809, y0=0.0, z0=0.0, x1=-3.809, y1=0.0, z1=cap_base_z,
    number_of_lines=6,
)
left_cap = model.meshpart.line.single_line(
    user_name="pile_left_cap", element=upper_pile, region=structure_region,
    x0=-3.809, y0=0.0, z0=cap_base_z, x1=-3.809, y1=0.0, z1=5.6,
    number_of_lines=2,
)

# The right pile has the same four segments on the other side of the cap.
right_soil = model.meshpart.line.single_line(
    user_name="pile_right_soil", element=embedded_pile, region=structure_region,
    x0=3.809, y0=0.0, z0=-14.3, x1=3.809, y1=0.0, z1=-1.0,
    number_of_lines=13,
)
right_top = model.meshpart.line.single_line(
    user_name="pile_right_top", element=embedded_pile, region=structure_region,
    x0=3.809, y0=0.0, z0=-1.0, x1=3.809, y1=0.0, z1=0.0,
    number_of_lines=1,
)
right_free = model.meshpart.line.single_line(
    user_name="pile_right_free", element=upper_pile, region=structure_region,
    x0=3.809, y0=0.0, z0=0.0, x1=3.809, y1=0.0, z1=cap_base_z,
    number_of_lines=6,
)
right_cap = model.meshpart.line.single_line(
    user_name="pile_right_cap", element=upper_pile, region=structure_region,
    x0=3.809, y0=0.0, z0=cap_base_z, x1=3.809, y1=0.0, z1=5.6,
    number_of_lines=2,
)
# --8<-- [end:piles]

# %% [markdown]
# ## Build the cap and rotate the bent

# %%
# --8<-- [start:cap]
# The solid cap carries its own distributed mass.
cap_material = model.material.nd.elastic_isotropic(
    user_name="cap_mat", E=aluminum_e, nu=aluminum_nu, rho=aluminum_density,
)
cap_element = model.element.brick.std(
    ndof=3, material=cap_material,
    b1=0.0, b2=0.0, b3=-aluminum_density * GRAVITY,
    lumped=True,
)
cap_part = model.meshpart.volume.uniform_rectangular_grid(
    user_name="cap", element=cap_element, region=structure_region,
    x_min=-5.72, x_max=5.72,
    y_min=-3.12, y_max=3.12,
    z_min=cap_base_z, z_max=cap_top_z,
    nx=11, ny=6, nz=3,
)
structure = [
    left_soil, left_top, left_free, left_cap,
    right_soil, right_top, right_free, right_cap, cap_part,
]
for part in structure:
    part.transform.rotate_z(angle=ANGLE)
# --8<-- [end:cap]

# %% [markdown]
# ## Couple the piles and assemble the model

# %%
# --8<-- [start:interfaces]
# The thesis interface diameter is 1.181 m, larger than the physical pile diameter.
interface_radius = 1.181 / 2.0
# Only the two deeper soil grids transfer force to the piles; the top 1 m does not.
model.interface.beam_solid_interface(
    name="pile_soil_interface_left", beam_part=left_soil,
    solid_parts=["soil_grid_1", "soil_grid_2"], radius=interface_radius,
)
model.interface.beam_solid_interface(
    name="pile_soil_interface_right", beam_part=right_soil,
    solid_parts=["soil_grid_1", "soil_grid_2"], radius=interface_radius,
)
model.interface.beam_solid_interface(
    name="pile_cap_interface_left", beam_part=left_cap,
    solid_parts=["cap"], radius=interface_radius,
)
model.interface.beam_solid_interface(
    name="pile_cap_interface_right", beam_part=right_cap,
    solid_parts=["cap"], radius=interface_radius,
)

model.assembler.create_section(
    meshparts=[
        "pile_left_soil", "pile_left_top", "pile_left_free", "pile_left_cap",
        "pile_right_soil", "pile_right_top", "pile_right_free", "pile_right_cap", "cap",
    ],
)
model.assembler.create_section(meshparts=["soil_grid_1", "soil_grid_2", "soil_grid_3"])
model.assembler.assemble()
model.constraint.mp.laminar_boundary(dofs=[1, 2, 3], bounds=(-27.9, 0.0), direction=3)
model.constraint.sp.fix_macro_z_min(dofs=[1, 1, 1], tol=1.0e-3)
# --8<-- [end:interfaces]

# %% [markdown]
# ## Define the base motion

# %%
# --8<-- [start:excitation]
samples = np.loadtxt(MOTION_FILE)
if samples.shape != (4096,) or not np.isfinite(samples).all():
    raise ValueError(f"Expected 4096 finite acceleration samples in {MOTION_FILE}")
motion = model.time_series.path(
    dt=MOTION_DT, filePath=str(MOTION_FILE.resolve()), factor=GRAVITY,
)
excitation = model.pattern.uniform_excitation(dof=1, time_series=motion)
# --8<-- [end:excitation]

# %% [markdown]
# ## Record the motion and the member forces

# %%
# --8<-- [start:recorders]
response = model.recorder.vtkhdf(
    name="response", file_base_name="response.vtkhdf",
    resp_types=["disp", "vel", "accel"], delta_t=0.02,
)
# The structural region holds the piles and the cap; the results keep the beams.
forces = model.recorder.vtkhdf(
    name="forces", file_base_name="forces.vtkhdf", region=structure_region,
    resp_types=["force3D"], delta_t=0.01,
)
# --8<-- [end:recorders]

# %% [markdown]
# ## Settle the soil, install the bent and shake it

# %%
if __name__ == "__main__":
    # --8<-- [start:analysis]
    # The first action on the bent is its activation, so it starts inactive.
    model.process.add_step(model.analysis.gravity(plastic=False), "Settle soil")
    model.process.add_step(model.actions.activate(meshparts=structure), "Install piles and cap")
    model.process.add_step(model.analysis.gravity(), "Balance soil and bent")
    model.process.add_step(excitation, "Apply the horizontal base motion")
    model.process.add_step(response, "Record the soil and structure")
    model.process.add_step(forces, "Record pile end forces")
    model.process.add_step(model.analysis.dynamic(final_time=FINAL_TIME), "Shake the bent")
    # --8<-- [end:analysis]

    # --8<-- [start:run]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    results = model.run(output_dir=OUTPUT)
    # --8<-- [end:run]

# %% [markdown]
# ## Compare the soil and the bent top with the experiment
#
# The recorder gives motion relative to the base, so the base record is added
# back. The bent-top acceleration is turned into the bent's own axes: the
# shaking drives its local x, or its local y at 90 degrees. The experiment's
# clock starts 11.45 s before the record.

# %%
if __name__ == "__main__":
    # --8<-- [start:accelerations]
    theta = math.radians(ANGLE)
    with results["response"].open() as recorded:
        time = recorded.times
        soil_point = recorded.nearest_point((0.0, 10.0, -0.5))  # 10 m from the bent
        soil_x = recorded.point_history("acceleration", soil_point, component="x")
        cap_point = recorded.nearest_point((0.0, 0.0, cap_top_z))
        cap_x = recorded.point_history("acceleration", cap_point, component="x")
        cap_y = recorded.point_history("acceleration", cap_point, component="y")

    record_time = np.arange(len(samples)) * MOTION_DT
    base = np.interp(time, record_time, samples * GRAVITY, right=0.0)
    soil_g = (soil_x + base) / GRAVITY
    bent_x_g = ((cap_x + base) * math.cos(theta) + cap_y * math.sin(theta)) / GRAVITY
    bent_y_g = (-(cap_x + base) * math.sin(theta) + cap_y * math.cos(theta)) / GRAVITY
    bent_g = bent_y_g if ANGLE == 90 else bent_x_g

    # Each channel's first sensor is the one on the north side.
    with h5py.File(EXPERIMENT_FILE, "r") as experiment:
        measured_time = experiment["time"][()] - 11.45
        measured_soil_g = experiment["free_field/acceleration/ax_soilTop_global/values"][0]
        if ANGLE == 90:
            # This transverse channel's axis convention is not confirmed.
            measured_bent_g = experiment["bent_top/theta_90/acceleration/ay_global/values"][0]
        else:
            measured_bent_g = experiment[f"bent_top/theta_{ANGLE}/acceleration/ax_local/values"][0]

    print(f"Soil at 0.5 m depth: peak {np.abs(soil_g).max():.3f} g, "
          f"measured {np.abs(measured_soil_g).max():.3f} g")
    print(f"Bent top: peak {np.abs(bent_g).max():.3f} g, "
          f"measured {np.abs(measured_bent_g).max():.3f} g")
    # --8<-- [end:accelerations]

# %% [markdown]
# ## Compare the pile bending moments with the gauges
#
# Each beam reports its end forces, the lower end first. The left pile's end
# moments are turned into bending about the bent's local y (local x at
# 90 degrees). No load acts between a beam's ends, so its moment varies
# linearly between them, and each gauge reads the moment of the beam it lies
# in. The gauge elevations are measured from the ground surface.

# %%
if __name__ == "__main__":
    # --8<-- [start:moments]
    with results["forces"].open() as recorded:
        mesh = recorded.mesh()
        steps = range(len(recorded.times))
        end_forces = np.stack([recorded.readers[0].cell_frame("force3D", step) for step in steps])

    # The left pile's beams below the cap, from the tip upward.
    centers = mesh.cell_centers().points
    local_x = centers[:, 0] * math.cos(theta) + centers[:, 1] * math.sin(theta)
    is_beam = mesh.celltypes == pv.CellType.LINE
    left_pile = np.flatnonzero(is_beam & np.isclose(local_x, -3.809) & (centers[:, 2] < cap_base_z))
    left_pile = left_pile[np.argsort(centers[left_pile, 2])]
    end_points = [mesh.get_cell(int(beam)).point_ids for beam in left_pile]
    end_z = mesh.points[end_points, 2]  # lower and upper end of each beam

    # The bending axis in global coordinates; the upper end's moment is reversed
    # so that both ends use the same sign.
    if ANGLE == 90:
        axis_x, axis_y = math.cos(theta), math.sin(theta)
    else:
        axis_x, axis_y = -math.sin(theta), math.cos(theta)
    lower_end = (end_forces[:, left_pile, 3] * axis_x + end_forces[:, left_pile, 4] * axis_y) / 1000
    upper_end = -(end_forces[:, left_pile, 9] * axis_x + end_forces[:, left_pile, 10] * axis_y) / 1000

    component = "Mxx" if ANGLE == 90 else "Myy"
    with h5py.File(EXPERIMENT_FILE, "r") as experiment:
        gauge_z = experiment[f"theta_{ANGLE}/{component}/depth"][()]
        gauge_moment = experiment[f"theta_{ANGLE}/{component}/moment"][()]

    print("Elevation (m)   measured min / max   model min / max (kN m)")
    for z, measured in zip(gauge_z, gauge_moment):
        beam = np.flatnonzero((end_z[:, 0] <= z + 1e-6) & (z <= end_z[:, 1] + 1e-6))[0]
        weight = (z - end_z[beam, 0]) / (end_z[beam, 1] - end_z[beam, 0])
        model_moment = (1 - weight) * lower_end[:, beam] + weight * upper_end[:, beam]
        print(f"{z:9.2f}   {measured.min():8.0f} / {measured.max():6.0f}"
              f"   {model_moment.min():8.0f} / {model_moment.max():6.0f}")
    # --8<-- [end:moments]

# %% [markdown]
# ## Plot the comparisons

# %%
if __name__ == "__main__":
    # --8<-- [start:plot]
    import matplotlib.pyplot as plt

    elevation = end_z.ravel()
    model_max = np.column_stack((lower_end.max(axis=0), upper_end.max(axis=0))).ravel()
    model_min = np.column_stack((lower_end.min(axis=0), upper_end.min(axis=0))).ravel()

    fig, (soil_axis, bent_axis, moment_axis) = plt.subplots(
        1, 3, figsize=(14, 4.5), layout="constrained", gridspec_kw={"width_ratios": [2, 2, 1]},
    )
    soil_axis.plot(time, soil_g, label="Femora")
    soil_axis.plot(measured_time, measured_soil_g, label="Experiment", alpha=0.8)
    soil_axis.set(xlim=(10, 40), xlabel="Time (s)", ylabel="Acceleration (g)",
                  title="Soil at 0.5 m depth")
    bent_axis.plot(time, bent_g, label="Femora")
    bent_axis.plot(measured_time, measured_bent_g, label="Experiment", alpha=0.8)
    bent_axis.set(xlim=(10, 40), xlabel="Time (s)", ylabel="Acceleration (g)", title="Bent top")
    moment_axis.plot(model_max, elevation, color="C0", label="Femora")
    moment_axis.plot(model_min, elevation, color="C0")
    moment_axis.scatter(gauge_moment.max(axis=1), gauge_z, color="C1", label="Experiment")
    moment_axis.scatter(gauge_moment.min(axis=1), gauge_z, color="C1")
    moment_axis.axhline(0.0, color="gray", linestyle="--", linewidth=0.8)
    moment_axis.set(xlabel=f"Left pile {component} (kN m)", ylabel="Elevation (m)")
    soil_axis.legend()
    soil_axis.grid(alpha=0.25)
    bent_axis.grid(alpha=0.25)
    moment_axis.grid(alpha=0.25)
    plt.show()
    # --8<-- [end:plot]
