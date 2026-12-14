# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

# femora-colab-input: examples/inputs/motions/FrequencySweep.acc
# femora-colab-input: examples/inputs/motions/FrequencySweep.time
# %% [markdown]
# # Nonlinear layered soil column
# Follow the shear response of loose sand during a horizontal frequency sweep.

# %%
# --8<-- [start:configuration]
import femora as fm
import numpy as np
from femora.utils.paths import motions_dir

COLUMN_WIDTH = 1.0
COLUMN_DEPTH = 18.0
GRAVITY = 9.81
RECORD_DT = 0.001
FINAL_TIME = 20.0
RECORDER_DT = 0.002
PEAK_SHEAR_STRAIN = 0.1
REFERENCE_PRESSURE = 80.0
PRESSURE_DEPENDENCE = 0.5

SOILS = {
    "dense_ottawa": {
        "shear_modulus": 145.0e6,
        "unit_weight": 19.9,
        "poisson_ratio": 0.3,
        "friction_angle": 40.0,
        "phase_transformation_angle": 27.0,
        "contraction": 0.03,
        "dilation_1": 0.8,
        "dilation_2": 5.0,
        "liquefaction_1": 0.0,
        "liquefaction_2": 0.0,
        "liquefaction_3": 0.0,
        "void_ratio": 0.45,
    },
    "loose_ottawa": {
        "shear_modulus": 75.0e6,
        "unit_weight": 19.1,
        "poisson_ratio": 0.3,
        "friction_angle": 29.0,
        "phase_transformation_angle": 29.0,
        "contraction": 0.21,
        "dilation_1": 0.0,
        "dilation_2": 0.0,
        "liquefaction_1": 10.0,
        "liquefaction_2": 0.02,
        "liquefaction_3": 1.0,
        "void_ratio": 0.85,
    },
    "dense_monterey": {
        "shear_modulus": 42.0e6,
        "unit_weight": 19.8,
        "poisson_ratio": 0.3,
        "friction_angle": 40.0,
        "phase_transformation_angle": 27.0,
        "contraction": 0.03,
        "dilation_1": 0.8,
        "dilation_2": 5.0,
        "liquefaction_1": 0.0,
        "liquefaction_2": 0.0,
        "liquefaction_3": 0.0,
        "void_ratio": 0.45,
    },
}

# From the base up: mesh part, soil, thickness (m), element height (m).
LAYERS = [
    ("dense_ottawa_lower", "dense_ottawa", 2.6, 1.3),
    ("dense_ottawa_middle", "dense_ottawa", 2.4, 1.2),
    ("dense_ottawa_upper", "dense_ottawa", 5.0, 1.0),
    ("loose_ottawa", "loose_ottawa", 6.0, 0.5),
    ("dense_monterey", "dense_monterey", 2.0, 0.5),
]
# --8<-- [end:configuration]


# %% [markdown]
# ## Define the nonlinear materials and build the mesh

# %%
# --8<-- [start:materials]
model = fm.Model(model_name="nonlinear_layered_soil_column")
elements = {}
for soil, properties in SOILS.items():
    # Convert Pa to kPa for the kN, m, s system.
    shear = properties["shear_modulus"] / 1000
    nu = properties["poisson_ratio"]
    bulk = 2 * shear * (1 + nu) / (3 * (1 - 2 * nu))
    density = properties["unit_weight"] / GRAVITY

    material = model.material.nd.pressure_depend_multi_yield(
        user_name=soil, nd=3, rho=density,
        refShearModul=shear, refBulkModul=bulk,
        frictionAng=properties["friction_angle"],
        peakShearStra=PEAK_SHEAR_STRAIN,
        refPress=REFERENCE_PRESSURE,
        pressDependCoe=PRESSURE_DEPENDENCE,
        PTAng=properties["phase_transformation_angle"],
        contrac=properties["contraction"],
        dilat1=properties["dilation_1"],
        dilat2=properties["dilation_2"],
        liquefac1=properties["liquefaction_1"],
        liquefac2=properties["liquefaction_2"],
        liquefac3=properties["liquefaction_3"],
        noYieldSurf=20,
        e=properties["void_ratio"],
    )
    elements[soil] = model.element.brick.ssp(ndof=3, material=material, b3=-GRAVITY * density)

damping = model.damping.frequency_rayleigh(
    user_name="soil_damping", f1=2.76, f2=13.84, damping_factor=0.03,
)
region = model.region.element(user_name="soil", damping=damping)

bottom = -COLUMN_DEPTH
for name, soil, thickness, size in LAYERS:
    top = bottom + thickness
    model.meshpart.volume.uniform_rectangular_grid(
        user_name=name, element=elements[soil], region=region,
        x_min=0.0, x_max=COLUMN_WIDTH,
        y_min=0.0, y_max=COLUMN_WIDTH,
        z_min=bottom, z_max=top,
        nx=1, ny=1, nz=round(thickness / size),
    )
    bottom = top
# --8<-- [end:materials]

# %% [markdown]
# ## Join the layers and fix the base

# %%
# --8<-- [start:assembly-and-constraints]
layer_names = [layer[0] for layer in LAYERS]
model.assembler.create_section(meshparts=layer_names)
model.assembler.assemble()
model.constraint.mp.laminar_boundary(
    bounds=(-COLUMN_DEPTH + 0.1, 0.0), dofs=[1, 2, 3], direction=3,
)
model.constraint.sp.fix_macro_z_min(dofs=[1, 1, 1], tol=1e-6)
# --8<-- [end:assembly-and-constraints]

# %% [markdown]
# ## Loading

# %%
# --8<-- [start:loading]
motion = motions_dir()
motion_factor = GRAVITY
sweep = model.time_series.path(
    filePath=(motion / "FrequencySweep.acc").as_posix(),
    fileTime=(motion / "FrequencySweep.time").as_posix(),
    factor=motion_factor,
)
excitation = model.pattern.uniform_excitation(dof=1, time_series=sweep)
# --8<-- [end:loading]

# %% [markdown]
# ## Recorders

# %%
# --8<-- [start:record]
recorder = model.recorder.vtkhdf(
    name="column", file_base_name="column.vtkhdf",
    resp_types=["accel", "stress3D6", "strain3D6"], delta_t=RECORDER_DT,
)
# --8<-- [end:record]

# %% [markdown]
# ## Steps and analysis

# %%
# --8<-- [start:steps]
gravity = model.analysis.gravity(tolerance=1e-9)
dynamic = model.analysis.dynamic(final_time=FINAL_TIME)

model.process.add_step(gravity, "Establish gravity and activate plasticity")
model.process.add_step(excitation, "Apply the base sweep")
model.process.add_step(recorder, "Record acceleration, stress and strain")
# --8<-- [end:steps]

if __name__ == "__main__":
    # --8<-- [start:run]
    model.process.add_step(dynamic, "Shake the column")
    results = model.run()
    # --8<-- [end:run]

# %% [markdown]
# ## Results

# %%
if __name__ == "__main__":
    # --8<-- [start:surface]
    with results["column"].open() as response:
        top = response.nearest_point((0.0, 0.0, 0.0), tolerance=1e-6)
        times = np.asarray(response.times)
        relative = np.asarray(response.point_history("acceleration", top, component="x"))
    print(f"Peak relative surface acceleration = {np.max(np.abs(relative)):.3f} m/s²")
    # --8<-- [end:surface]

    # --8<-- [start:amplification]
    # Sample both signals on the same uniform clock before taking the FFT.
    time = np.arange(RECORDER_DT, FINAL_TIME, RECORDER_DT)
    input_time = np.loadtxt(motion / "FrequencySweep.time")
    input_acceleration = np.loadtxt(motion / "FrequencySweep.acc") * motion_factor
    base = np.interp(time, input_time, input_acceleration)
    surface = base + np.interp(time, times, relative)

    frequency = np.fft.rfftfreq(len(time), RECORDER_DT)
    base_amplitude = np.abs(np.fft.rfft(base))
    surface_amplitude = np.abs(np.fft.rfft(surface))

    # The first 20 seconds of shaking cover the lower part of the sweep.
    band = (frequency >= 0.5) & (frequency <= 11.0)
    amplification = surface_amplitude[band] / base_amplitude[band]
    frequency = frequency[band]
    peak = np.argmax(amplification)
    print(f"Peak amplification = {amplification[peak]:.2f} at {frequency[peak]:.2f} Hz")
    # --8<-- [end:amplification]

    # --8<-- [start:loop]
    with results["column"].open() as response:
        centers = response.mesh(0).cell_centers().points
        cell = int(np.argmin(np.abs(centers[:, 2] + 5.25)))
        # Components are ordered xx, yy, zz, xy, yz, zx.
        stress = np.asarray(response.cell_history("stress3D6", cell))[:, 5]
        strain = np.asarray(response.cell_history("strain3D6", cell))[:, 5]
    strain_percent = 100 * strain
    print(f"Peak shear strain = {np.max(np.abs(strain_percent)):.4f}%")
    # --8<-- [end:loop]
