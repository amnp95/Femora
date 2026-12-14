# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

# femora-colab-input: examples/inputs/motions/ricker_surface.acc
# femora-colab-input: examples/inputs/motions/ricker_surface.time
# %% [markdown]
# # Deconvolved Ricker-wave site response
# Find the base motion that produces a prescribed pulse at the surface.
# Use metres, kilonewtons, tonnes and seconds.

# %%
# --8<-- [start:soil]
import femora as fm
import numpy as np
from femora.tools.transferFunction import TimeHistory, TransferFunction
from femora.utils.paths import motions_dir

model = fm.Model(model_name="ricker")
g = 9.81
nu = 0.3
f1, f2 = 2.76, 13.84
ratio = 0.03
damping = model.damping.frequency_rayleigh(
    user_name="soil_damping", f1=f1, f2=f2, damping_factor=ratio,
)
region = model.region.element(user_name="soil", damping=damping)

# From base to surface: name, shear modulus (kPa), unit weight (kN/m³),
# thickness (m), number of elements.
layers = [
    ("dense_ottawa_lower", 145_000, 19.9, 2.6, 2),
    ("dense_ottawa_middle", 145_000, 19.9, 2.4, 2),
    ("dense_ottawa_upper", 145_000, 19.9, 5.0, 5),
    ("loose_ottawa", 75_000, 19.1, 6.0, 12),
    ("dense_monterey", 42_000, 19.8, 2.0, 4),
]
# --8<-- [end:soil]

# %% [markdown]
# ## Calculate the base motion

# %%
# --8<-- [start:motion]
motions = motions_dir()
pulse = TimeHistory.load(
    acc_file=str(motions / "ricker_surface.acc"),
    time_file=str(motions / "ricker_surface.time"),
    unit_in_g=True,
)

# The transfer function reads the layers from the surface down.
profile = []
for name, shear, weight, thickness, count in reversed(layers):
    density = weight / g
    profile.append({
        "h": thickness, "vs": np.sqrt(shear / density), "rho": density * 1000,
        "damping": ratio, "damping_type": "rayleigh", "f1": f1, "f2": f2,
    })

transfer = TransferFunction(
    soil_profile=profile,
    rock={"vs": 8000.0, "rho": 2000.0, "damping": 0.0},
    f_max=50.0,
)
base, target, _ = transfer.deconvolve(pulse, return_all=True)
# --8<-- [end:motion]

# %% [markdown]
# ## Build the column from the base up

# %%
# --8<-- [start:mesh]
bottom = -18.0
for name, shear, weight, thickness, count in layers:
    soil = model.material.nd.elastic_isotropic(
        user_name=name, E=2 * shear * (1 + nu), nu=nu, rho=weight / g,
    )
    brick = model.element.brick.std(ndof=3, material=soil, b3=-weight)
    model.meshpart.volume.uniform_rectangular_grid(
        user_name=name, element=brick, region=region,
        x_min=0, x_max=1, nx=1,
        y_min=0, y_max=1, ny=1,
        z_min=bottom, z_max=bottom + thickness, nz=count,
    )
    bottom += thickness

names = [layer[0] for layer in layers]
model.assembler.create_section(meshparts=names, num_partitions=0, merge_points=True)
model.assembler.assemble(merge_points=True)
model.constraint.mp.laminar_boundary(bounds=(-17.9, 0.0), dofs=[1, 2, 3], direction=3)
model.constraint.sp.fix_macro_z_min(dofs=[1, 1, 1], tol=1e-6)
# --8<-- [end:mesh]

# %% [markdown]
# ## Apply the calculated acceleration along x

# %%
# --8<-- [start:loading]
series = model.time_series.path(
    time=base.time.tolist(), values=base.acceleration.tolist(), factor=g,
)
excitation = model.pattern.uniform_excitation(dof=1, time_series=series)
# --8<-- [end:loading]

# %% [markdown]
# ## Record the column response

# %%
# --8<-- [start:recorder]
dt = 0.001
recorder = model.recorder.vtkhdf(
    name="column", resp_types=["accel", "disp", "vel"], delta_t=dt,
)
# --8<-- [end:recorder]

# %% [markdown]
# ## Establish gravity and shake the column

# %%
# --8<-- [start:analysis]
gravity = model.analysis.gravity()
shaking = model.analysis.dynamic(final_time=5.0, scheme="implicit", dt=dt)

model.process.add_step(gravity, "Establish gravity")
model.process.add_step(excitation, "Apply the base motion")
model.process.add_step(recorder, "Record the column response")
model.process.add_step(shaking, "Shake the column")
results = model.run()
# --8<-- [end:analysis]

# %% [markdown]
# ## Compare absolute surface acceleration with the target

# %%
# --8<-- [start:results]
with results.open() as response:
    top = response.nearest_point((0, 0, 0), tolerance=1e-6)
    time = np.asarray(response.times)
    relative = np.asarray(response.point_history("acceleration", top, component="x"))

base_g = np.interp(time, base.time, base.acceleration, left=0, right=0)
surface_g = relative / g + base_g
target_g = np.interp(time, target.time, target.acceleration, left=0, right=0)
active = time <= target.time[-1]
error = surface_g[active] - target_g[active]
relative_rms = np.linalg.norm(error) / np.linalg.norm(target_g[active])
print(f"Peak surface acceleration = {np.max(np.abs(surface_g)):.3f} g")
print(f"Normalized RMS error = {relative_rms:.2%}")
# --8<-- [end:results]

# %% [markdown]
# ## Plot the motions (optional)

# %%
# --8<-- [start:plots]
WRITE_PLOTS = False
if WRITE_PLOTS:
    import matplotlib.pyplot as plt

    for name, values, label in [
        ("deconvolved-motion", base_g, "Base"),
        ("surface-response-comparison", surface_g, "Femora"),
    ]:
        fig, ax = plt.subplots(figsize=(8, 3), layout="constrained")
        ax.plot(time[active], values[active], label=label)
        ax.plot(time[active], target_g[active], "--", label="Target")
        ax.set(xlabel="Time (s)", ylabel="Acceleration (g)")
        ax.legend()
        fig.savefig(results.output_dir / f"{name}.png", dpi=160)
        plt.close(fig)
# --8<-- [end:plots]

# %% [markdown]
# ## Animate the horizontal motion (optional)

# %%
# --8<-- [start:movie]
WRITE_MOVIE = False
if WRITE_MOVIE:
    import imageio_ffmpeg
    import matplotlib.pyplot as plt
    from matplotlib.animation import FFMpegWriter
    from matplotlib.collections import PolyCollection

    # Draw a vertical section through the column during the pulse.
    with results.open() as response:
        mesh = response.mesh()
        points = mesh.points
        faces = [mesh.get_cell(i).point_ids for i in range(mesh.n_cells)]
        front = np.asarray(faces)[:, [0, 1, 5, 4]]
        z = mesh.cell_centers().points[:, 2]
        colors = np.array(["#315c6d", "#c59652", "#b65f3a"])[np.digitize(z, [-8, -2])]
        fig, ax = plt.subplots(figsize=(4, 6), layout="constrained")
        column = PolyCollection([], facecolors=colors, edgecolors="black", linewidths=0.6)
        ax.add_collection(column)
        ax.set(xlim=(-1, 2), ylim=(-18, 0), aspect="equal", ylabel="Elevation (m)")
        ax.set_xticks([])
        plt.rcParams["animation.ffmpeg_path"] = imageio_ffmpeg.get_ffmpeg_exe()
        writer = FFMpegWriter(fps=40)
        with writer.saving(fig, str(results.output_dir / "response.mp4"), dpi=100):
            for step in np.flatnonzero((time >= 1.7) & (time <= 2.35))[::2]:
                displacement = np.concatenate(list(response.iter_blocks("displacement", step=int(step))))
                section = points[:, [0, 2]].copy()
                section[:, 0] += 150 * displacement[:, 0]
                column.set_verts(section[front])
                ax.set_title(f"{time[step]:.3f} s")
                writer.grab_frame()
        plt.close(fig)
# --8<-- [end:movie]
