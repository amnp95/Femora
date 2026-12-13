"""Run a five-story steel braced frame under the Kobe record or a lateral pushover."""

# Define the building in metres, kN, tonnes and seconds.

# --8<-- [start:geometry]
from pathlib import Path

import numpy as np
from femora import Model
from femora.tools.buildings import SteelConcentricallyBracedFrame3D

model = Model(model_name="steel_frame")

geometry = dict(
    num_stories=5,
    x_bays=[8, 8, 8],
    y_bays=[8, 8, 8],
    story_heights=[4, 3.5, 3.5, 3.5, 3.5],
    floor_masses=[250, 250, 250, 250, 200],
)
# --8<-- [end:geometry]

# --8<-- [start:sections]
geometry.update(
    column_sections="W14X90",
    beam_sections="W18X35",
    brace_sections="HSS8X8X3/8",
    member_formulation="force_based",
)
building = SteelConcentricallyBracedFrame3D(**geometry)
# --8<-- [end:sections]

# --8<-- [start:materials]
nonlinear = True
yield_strength = 150000  # kPa
steel_E = 200e6          # kPa
G = 76.923076923e6       # kPa
material_density = 7.85  # tonnes per cubic metre

if nonlinear:
    steel = model.material.uniaxial.steel01(
        user_name="steel", Fy=yield_strength, E0=steel_E, b=0.01,
    )
else:
    steel = model.material.uniaxial.elastic(user_name="steel", E=steel_E)
# --8<-- [end:materials]

# --8<-- [start:assembly]
building.build(
    model=model,
    material=steel,
    G=G,
    material_density=material_density,
)

model.assembler.create_section(
    meshparts=[building.name_prefix],
    num_partitions=1,
)
model.assembler.assemble(merge_points=True)
# --8<-- [end:assembly]

# --8<-- [start:constraints]
building.apply_fixed_base(model)
building.create_rigid_diaphragms(model)
# --8<-- [end:constraints]

# Define the loads and the response to record.

# --8<-- [start:gravity]
weight = building.create_gravity_pattern(model, g=9.81)
gravity = model.analysis.gravity(tolerance=1.0e-9)
# --8<-- [end:gravity]

# --8<-- [start:case]
analysis_type = "earthquake"  # "earthquake" or "pushover"
# --8<-- [end:case]

if analysis_type == "earthquake":
    motion_folder = Path(__file__).resolve().parents[1] / "inputs/motions"
    # --8<-- [start:earthquake-load]
    dt = 0.01
    final_time = 42.01
    time = np.r_[0, np.loadtxt(motion_folder / "kobe.time")]
    acceleration = np.r_[0, np.loadtxt(motion_folder / "kobe.acc")] * 9.81
    series = model.time_series.path(time=time.tolist(), values=acceleration.tolist())
    lateral = model.pattern.uniform_excitation(dof=1, time_series=series)
    # --8<-- [end:earthquake-load]
elif analysis_type == "pushover":
    # --8<-- [start:pushover-load]
    target_base_shear = 5000  # kN
    push_steps = 60
    lateral = building.create_pushover_pattern(
        model,
        time_series=model.time_series.linear(),
        base_shear=target_base_shear,
        direction="x",
        distribution="mass_height",
    )
    # --8<-- [end:pushover-load]
else:
    raise ValueError("Choose earthquake or pushover")

# --8<-- [start:damping]
if analysis_type == "earthquake":
    damping_ratio = 0.02
    modes = building.get_modes(num_modes=6)
    reference_frequency = modes.frequencies[0]
    alpha_m = 2 * damping_ratio * 2 * np.pi * reference_frequency
    building.region.damping = model.damping.rayleigh(alphaM=alpha_m)
# --8<-- [end:damping]

# --8<-- [start:recorder]
units = dict(length="m", force="kN", moment="kN*m", acceleration="m/s^2")
recorder = building.get_recorders(
    model,
    file_name="response.vtkhdf",
    units=units,
    delta_t=dt if analysis_type == "earthquake" else None,
    acceleration_basis="relative",
    abscissa="time_s" if analysis_type == "earthquake" else "load_factor",
)
# --8<-- [end:recorder]

# Choose the analysis before adding steps to the process.

# --8<-- [start:analysis]
if analysis_type == "earthquake":
    response = model.analysis.dynamic(final_time=final_time, scheme="implicit", dt=dt)
else:
    response = model.analysis.static(steps=push_steps, solution="relaxation")
# --8<-- [end:analysis]

# --8<-- [start:process]
model.process.add_step(weight, "Apply floor weights")
model.process.add_step(gravity, "Establish gravity equilibrium")
model.process.add_step(lateral, "Apply lateral loading")
model.process.add_step(recorder, "Record the building response")
model.process.add_step(response, analysis_type)
# --8<-- [end:process]

# --8<-- [start:run]
results = model.run()
# --8<-- [end:run]

output = results.output_dir
print("Run folder:", output)
if analysis_type == "earthquake":
    np.savetxt(output / "ground_motion.csv", np.column_stack((time, acceleration)),
               delimiter=",", header="time_s,acceleration_m_s2", comments="")

# Read the response. Enable the optional outputs here.
plot_response = False
save_csv = False

# --8<-- [start:read-results]
with results[recorder].open() as response:
    displacement = response.floor_displacement("x", relative_to_base=True)
    drift = response.interstory_drift("x")
    shear = response.base_shear("x")["base"]
    roof = displacement.iloc[:, -1] * 1000  # mm
    # --8<-- [end:read-results]

    # --8<-- [start:export-results]
    if save_csv:
        fields = ["floor_displacement", "interstory_drift", "base_shear"]
        response.export_csv(output / "processed", responses=fields)
        summary = response.summary(responses=fields)
        summary.to_csv(output / "processed/summary.csv", index=False)
    # --8<-- [end:export-results]

    if analysis_type == "earthquake" and (plot_response or save_csv):
        # Add the ground acceleration once to the relative floor response.
        sample_time = roof.index.to_numpy()
        ground = np.interp(sample_time, time, acceleration, left=0, right=0)
        absolute = response.floor_acceleration(
            "x", basis="absolute", ground_motion=(sample_time, ground),
        )
        if save_csv:
            absolute.to_csv(output / "processed/floor_absolute_acceleration.csv")

print(f"Peak roof displacement: {roof.abs().max():.3f} mm")
print(f"Peak interstory drift: {100 * drift.abs().max().max():.4f}%")
print(f"Peak base shear: {shear.abs().max():.2f} kN")

# --8<-- [start:plot]
if plot_response:
    import matplotlib.pyplot as plt

    if analysis_type == "pushover":
        figure, axis = plt.subplots(figsize=(7, 4))
        axis.plot(roof, shear / 1000)
        axis.set(xlabel="Roof displacement (mm)", ylabel="Base shear (MN)")
    else:
        figure, axes = plt.subplots(4, 1, figsize=(10, 9), sharex=True)
        roof.plot(ax=axes[0], ylabel="Roof motion (mm)")
        absolute.iloc[:, -1].plot(ax=axes[1], ylabel="Acceleration (m/s²)")
        (drift * 100).plot(ax=axes[2], ylabel="Story drift (%)")
        axes[2].legend(title="Story", ncol=5)
        (shear / 1000).plot(ax=axes[3], xlabel="Time (s)", ylabel="Base shear (MN)")
    figure.tight_layout()
    figure.savefig(output / f"{analysis_type}.png", dpi=160)
    plt.show()
# --8<-- [end:plot]
