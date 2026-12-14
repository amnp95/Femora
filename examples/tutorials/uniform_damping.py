# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

# %% [markdown]
# # Uniform damping
# Compare the free vibration of two cantilevers after the same base pulse.
# Use metres, kilonewtons, tonnes and seconds.

# %%
# --8<-- [start:damping]
import femora as fm
import numpy as np

model = fm.Model(model_name="uniform_damping")
damping = model.damping.uniform(dampingRatio=0.05, freql=0.5, freq2=20.0)
region = model.region.element(user_name="damped", damping=damping)
# --8<-- [end:damping]

# %% [markdown]
# ## Build the 1 Hz cantilever

# %%
# --8<-- [start:slow]
length = 3.0
tip_mass = 10.0
E = 2.0e8
axes = model.transformation.transformation3d(
    transf_type="Linear", vecxz_x=1.0, vecxz_y=0.0, vecxz_z=0.0,
)

slow_frequency = 1.0
slow_tip = (0.0, 0.0, length)
stiffness = tip_mass * (2 * np.pi * slow_frequency)**2
inertia = stiffness * length**3 / (3 * E)

slow_section = model.section.beam.elastic(
    user_name="section_slow", E=E, A=0.01, Iz=inertia, Iy=inertia,
    G=E / 2.6, J=2 * inertia,
)
slow_beam = model.element.beam.disp(
    ndof=6, section=slow_section, transformation=axes, numIntgrPts=2,
)
model.meshpart.line.single_line(
    user_name="slow", element=slow_beam, region=region, number_of_lines=4,
    x0=0.0, y0=0.0, z0=0.0, x1=0.0, y1=0.0, z1=length,
)
model.mass.meshpart.closest_point(
    "slow", slow_tip, [tip_mass, tip_mass, tip_mass, 0, 0, 0],
)
# --8<-- [end:slow]

# %% [markdown]
# ## Build the 10 Hz cantilever

# %%
# --8<-- [start:fast]
fast_frequency = 10.0
fast_tip = (5.0, 0.0, length)
stiffness = tip_mass * (2 * np.pi * fast_frequency)**2
inertia = stiffness * length**3 / (3 * E)

fast_section = model.section.beam.elastic(
    user_name="section_fast", E=E, A=0.01, Iz=inertia, Iy=inertia,
    G=E / 2.6, J=2 * inertia,
)
fast_beam = model.element.beam.disp(
    ndof=6, section=fast_section, transformation=axes, numIntgrPts=2,
)
model.meshpart.line.single_line(
    user_name="fast", element=fast_beam, region=region, number_of_lines=4,
    x0=5.0, y0=0.0, z0=0.0, x1=5.0, y1=0.0, z1=length,
)
model.mass.meshpart.closest_point(
    "fast", fast_tip, [tip_mass, tip_mass, tip_mass, 0, 0, 0],
)
# --8<-- [end:fast]

# %% [markdown]
# ## Assemble both cantilevers and fix their bases

# %%
# --8<-- [start:assembly]
model.assembler.create_section(["slow", "fast"], num_partitions=0, merge_points=True)
model.assembler.assemble(merge_points=True)
model.constraint.sp.fix_z(zCoordinate=0.0, dofs=[1, 1, 1, 1, 1, 1], tol=1e-9)
# --8<-- [end:assembly]

# %% [markdown]
# ## Apply a half-sine base acceleration along x

# %%
# --8<-- [start:pulse]
duration = 0.05
end_time = 10.0
pulse_time = np.linspace(0, duration, 11)
acceleration = np.sin(np.pi * pulse_time / duration)
series = model.time_series.path(
    time=[*pulse_time, end_time + 1.0], values=[*acceleration, 0.0],
)
pulse = model.pattern.uniform_excitation(dof=1, time_series=series)
# --8<-- [end:pulse]

# %% [markdown]
# ## Record displacement at every time step

# %%
# --8<-- [start:recorder]
dt = 0.002
recorder = model.recorder.vtkhdf(name="tips", resp_types=["disp"], delta_t=dt)
# --8<-- [end:recorder]

# %% [markdown]
# ## Define the analysis and run the model

# %%
# --8<-- [start:analysis]
vibration = model.analysis.dynamic(final_time=end_time, scheme="implicit", dt=dt)

model.process.add_step(pulse, "Apply the base pulse")
model.process.add_step(recorder, "Record displacements")
model.process.add_step(vibration, "Run the pulse and free vibration")
results = model.run()
# --8<-- [end:analysis]

# %% [markdown]
# ## Measure damping from successive positive peaks

# %%
# --8<-- [start:results]
with results.open() as response:
    time = np.asarray(response.times)
    slow_node = response.nearest_point(slow_tip, tolerance=1e-6)
    fast_node = response.nearest_point(fast_tip, tolerance=1e-6)
    slow_disp = np.asarray(response.point_history("displacement", slow_node, component="x"))
    fast_disp = np.asarray(response.point_history("displacement", fast_node, component="x"))


def damping_ratio(u):
    """Estimate damping from successive positive peaks.

    Args:
        u: Tip displacements during free vibration.

    Returns:
        Damping ratio as a fraction of critical damping.

    Example:
        >>> ratio = damping_ratio(slow_disp[time > 0.1])
    """
    peaks = u[1:-1][(u[1:-1] > u[:-2]) & (u[1:-1] >= u[2:])]
    peaks = peaks[peaks > 0.001 * peaks.max()]
    cycles = np.arange(len(peaks))
    slope, _ = np.polyfit(cycles, np.log(peaks), 1)
    decrement = -slope
    return decrement / np.sqrt(4 * np.pi**2 + decrement**2)


free = time > 2 * duration
slow_ratio = damping_ratio(slow_disp[free])
fast_ratio = damping_ratio(fast_disp[free])
print(f"{slow_frequency:g} Hz: {100 * slow_ratio:.2f}% damping")
print(f"{fast_frequency:g} Hz: {100 * fast_ratio:.2f}% damping")
# --8<-- [end:results]
