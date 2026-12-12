# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

# femora-colab-input: examples/inputs/motions/FrequencySweep.acc
# femora-colab-input: examples/inputs/motions/FrequencySweep.time
# %% [markdown]
# # Layered elastic soil column
# Shake an 18 m column and find which frequencies the soil amplifies.

# %%
# --8<-- [start:configuration]
from pathlib import Path

import femora as fm
import numpy as np

COLUMN_WIDTH = 1.0
COLUMN_DEPTH = 18.0
GRAVITY = 9.81
RECORD_DT = 0.001
FINAL_TIME = 50.0
RECORDER_DT = 0.002
DAMPING = dict(f1=2.76, f2=13.84, damping_factor=0.03)
POISSON = 0.3

# From base to surface: name, G (Pa), unit weight (kN/m³), thickness (m), cell height (m).
LAYERS = [
    ("dense_ottawa_lower", 145.0e6, 19.9, 2.6, 1.3),
    ("dense_ottawa_middle", 145.0e6, 19.9, 2.4, 1.2),
    ("dense_ottawa_upper", 145.0e6, 19.9, 5.0, 1.0),
    ("loose_ottawa", 75.0e6, 19.1, 6.0, 0.5),
    ("dense_monterey", 42.0e6, 19.8, 2.0, 0.5),
]
# --8<-- [end:configuration]

# %% [markdown]
# ## Build the layers from the base up
# Convert the shear modulus from Pa to kPa for a consistent kN, m, s system.

# %%
# --8<-- [start:layered-mesh]
model = fm.Model(model_name="layered_elastic_soil_column")
damping = model.damping.frequency_rayleigh(user_name="soil_damping", **DAMPING)
region = model.region.element(user_name="soil", damping=damping)

bottom = -COLUMN_DEPTH
for name, shear_modulus, unit_weight, thickness, size in LAYERS:
    top = bottom + thickness
    density = unit_weight / GRAVITY
    young_modulus = 2 * shear_modulus * (1 + POISSON) / 1000  # kPa
    material = model.material.nd.elastic_isotropic(
        user_name=name,
        E=young_modulus,
        nu=POISSON,
        rho=density,
    )
    element = model.element.brick.ssp(ndof=3, material=material, b3=-GRAVITY * density)
    model.meshpart.volume.uniform_rectangular_grid(
        user_name=name, element=element, region=region,
        x_min=0.0, x_max=COLUMN_WIDTH,
        y_min=0.0, y_max=COLUMN_WIDTH,
        z_min=bottom, z_max=top,
        nx=1, ny=1, nz=round(thickness / size),
    )
    bottom = top
# --8<-- [end:layered-mesh]

# %% [markdown]
# ## Join the layers and fix the base

# %%
# --8<-- [start:assembly-and-constraints]
layer_names = [layer[0] for layer in LAYERS]
model.assembler.create_section(meshparts=layer_names, num_partitions=0, merge_points=True)
model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
model.constraint.mp.laminar_boundary(
    bounds=(-COLUMN_DEPTH + 0.1, 0.0), dofs=[1, 2, 3], direction=3,
)
model.constraint.sp.fix_macro_z_min(dofs=[1, 1, 1], tol=1e-6)
# --8<-- [end:assembly-and-constraints]

# %% [markdown]
# ## Loading

# %%
# --8<-- [start:loading]
# The script and notebook use the same input files in examples/inputs.
folder = Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd()
motion = folder.parent / "inputs" / "motions"
if not motion.is_dir():  # Notebook launched from the repository root
    motion = folder / "examples" / "inputs" / "motions"

sweep = model.time_series.path(
    filePath=(motion / "FrequencySweep.acc").as_posix(),
    fileTime=(motion / "FrequencySweep.time").as_posix(),
    factor=GRAVITY,
)
excitation = model.pattern.uniform_excitation(dof=1, time_series=sweep)
# --8<-- [end:loading]

# %% [markdown]
# ## Recorders

# %%
# --8<-- [start:record]
recorder = model.recorder.vtkhdf(
    name="column", file_base_name="column.vtkhdf", resp_types=["accel"], delta_t=RECORDER_DT,
)
fields = model.recorder.vtkhdf(
    name="site_response", resp_types=["accel", "disp", "vel"], delta_t=0.01,
)
# --8<-- [end:record]

# %% [markdown]
# ## Steps and analysis

# %%
# --8<-- [start:steps]
model.process.add_step(model.analysis.gravity(), "The column at rest under its weight")
model.process.add_step(excitation, "The base sweep")
model.process.add_step(recorder, "Record the accelerations")
# --8<-- [end:steps]
if __name__ == "__main__":
    # --8<-- [start:run]
    model.process.add_step(fields, "Record the column deformation")
    model.process.add_step(model.analysis.dynamic(final_time=FINAL_TIME), "Shake")

    results = model.run()
    # --8<-- [end:run]

    # Recover absolute acceleration at the surface.
    # --8<-- [start:surface]
    with results["column"].open() as response:
        top = response.nearest_point((0.0, 0.0, 0.0), tolerance=1e-6)
        times = response.times
        relative = response.point_history("acceleration", top, component="x")

    base_time = np.loadtxt(motion / "FrequencySweep.time")
    base_acceleration = GRAVITY * np.loadtxt(motion / "FrequencySweep.acc")
    absolute = relative + np.interp(times, base_time, base_acceleration)
    print(f"Peak surface acceleration = {np.max(np.abs(absolute)):.3f} m/s²")
    # --8<-- [end:surface]

    # Resample the relative response before adding the input on the same grid.
    # --8<-- [start:transfer]
    time = np.arange(RECORDER_DT, FINAL_TIME, RECORDER_DT)
    base = np.interp(time, base_time, base_acceleration)
    surface = np.interp(time, times, relative) + base
    frequency = np.fft.rfftfreq(time.size, d=RECORDER_DT)
    base_amplitude = np.abs(np.fft.rfft(base))
    surface_amplitude = np.abs(np.fft.rfft(surface))

    # Ignore frequencies where the sweep has negligible energy.
    keep = base_amplitude > 0.001 * base_amplitude.max()
    frequency = frequency[keep]
    amplification = surface_amplitude[keep] / base_amplitude[keep]
    peak = np.argmax(amplification)
    print(f"Strongest amplification = {amplification[peak]:.1f} at {frequency[peak]:.2f} Hz")
    # --8<-- [end:transfer]

# %% [markdown]
# ## Create a deformation video (optional)
# Set WRITE_VIDEO to True to save the movie from the recorded displacement field.

# %%
# --8<-- [start:video]
WRITE_VIDEO = False
if __name__ == "__main__" and WRITE_VIDEO:
    with results["site_response"].open() as response:
        # Color each element by the elevation of its center.
        mesh = response.mesh()
        elevation = mesh.cell_centers().points[:, 2]
        mesh.cell_data["Soil layer"] = np.digitize(elevation, [-8.0, -2.0])

        movie = response.deformation_renderer()
        movie.deform_by("displacement", scale=15)
        movie.color_by(
            "Soil layer", location="cell", categories=True,
            cmap=["#315c6d", "#c59652", "#b65f3a"], show_scalar_bar=False,
        )
        movie.set_view(background="#f6f4ef")
        movie.write(results.output_dir / "response.mp4", stride=2, frame_rate=50)
# --8<-- [end:video]
