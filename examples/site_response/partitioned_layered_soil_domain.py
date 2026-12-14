# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

# femora-colab-input: examples/inputs/motions/FrequencySweep.acc
# femora-colab-input: examples/inputs/motions/FrequencySweep.time

# %% [markdown]
# # Partitioned layered soil domain
# Extend the elastic column to a 10 m by 10 m domain. Run the model
# locally with Femora or export it for OpenSeesMP.

# %%
import os
from pathlib import Path

from femora import runtime

# --8<-- [start:imports]
import numpy as np

from femora import Model
from femora.utils.paths import motions_dir
# --8<-- [end:imports]

# The optional OpenSees export uses the requested number of partitions.
partitions = os.environ.get("FEMORA_EXAMPLE_PARTITIONS")
export_tcl = partitions is not None
ranks = int(partitions or 0)

# --8<-- [start:configuration]
DOMAIN_WIDTH = 10.0
DOMAIN_DEPTH = 18.0
HORIZONTAL_ELEMENT_SIZE = 1.0
GRAVITY = 9.81
DYNAMIC_FINAL_TIME = 40.0

LAYERS = [
    ("dense_ottawa_lower", 145.0e6, 19.9, 2.6, 1.3),
    ("dense_ottawa_middle", 145.0e6, 19.9, 2.4, 1.2),
    ("dense_ottawa_upper", 145.0e6, 19.9, 5.0, 1.0),
    ("loose_ottawa", 75.0e6, 19.1, 6.0, 0.5),
    ("dense_monterey", 42.0e6, 19.8, 2.0, 0.5),
]
# --8<-- [end:configuration]


# %% [markdown]
# ## Build the three-dimensional profile
#
# The material profile and vertical discretization match the column example.
# Only the horizontal footprint changes: each elevation now contains a 10 by 10
# grid of brick elements.

# %%
# --8<-- [start:model-and-mesh]
model = Model(model_name="partitioned_layered_soil_domain")
damping = model.damping.frequency_rayleigh(
    user_name="soil_damping",
    f1=2.76,
    f2=13.84,
    damping_factor=0.03,
)
soil_region = model.region.element(user_name="soil_domain", damping=damping)

z_bottom = -DOMAIN_DEPTH
layer_names = []
horizontal_cells = round(DOMAIN_WIDTH / HORIZONTAL_ELEMENT_SIZE)

for name, shear_modulus, unit_weight, thickness, element_size in LAYERS:
    density = unit_weight / GRAVITY
    young_modulus = 2.0 * shear_modulus * 1.3 / 1_000.0

    material = model.material.nd.elastic_isotropic(
        user_name=f"{name}_material",
        E=young_modulus,
        nu=0.3,
        rho=density,
    )
    element = model.element.brick.std(
        lumped=True,
        ndof=3,
        material=material,
        b3=-GRAVITY * density,
    )
    model.meshpart.volume.uniform_rectangular_grid(
        user_name=name,
        element=element,
        region=soil_region,
        x_min=-DOMAIN_WIDTH / 2.0,
        x_max=DOMAIN_WIDTH / 2.0,
        y_min=-DOMAIN_WIDTH / 2.0,
        y_max=DOMAIN_WIDTH / 2.0,
        z_min=z_bottom,
        z_max=z_bottom + thickness,
        nx=horizontal_cells,
        ny=horizontal_cells,
        nz=round(thickness / element_size),
    )
    layer_names.append(name)
    z_bottom += thickness
# --8<-- [end:model-and-mesh]


# %% [markdown]
# ## Partition and constrain the domain
#
# Use a single assembly section. Only OpenSeesMP needs the explicit METIS cut.

# %%
if ranks > 1:
    # --8<-- [start:metis]
    model.assembler.create_section(
        meshparts=layer_names, num_partitions=ranks, partitioner="metis",
    )
    # --8<-- [end:metis]
else:
    # --8<-- [start:section]
    model.assembler.create_section(meshparts=layer_names)
    # --8<-- [end:section]

# --8<-- [start:constraints]
model.assembler.assemble()
model.constraint.mp.laminar_boundary(
    bounds=(-DOMAIN_DEPTH + 0.1, 0.0),
    dofs=[1, 2, 3],
    direction=3,
)
model.constraint.sp.fix_macro_z_min(dofs=[1, 1, 1], tol=1.0e-6)
# --8<-- [end:constraints]


# %% [markdown]
# ## Apply the motion and define the analyses

# %%
# --8<-- [start:loading]
motion_directory = motions_dir()
excitation = model.time_series.path(
    filePath=(motion_directory / "FrequencySweep.acc").resolve().as_posix(),
    fileTime=(motion_directory / "FrequencySweep.time").resolve().as_posix(),
    factor=GRAVITY,
)
uniform_excitation = model.pattern.uniform_excitation(
    dof=1,
    time_series=excitation,
)
# --8<-- [end:loading]

# %%
# --8<-- [start:recorder]
response_recorder = model.recorder.vtkhdf(
    file_base_name="partitioned_site_response.vtkhdf",
    resp_types=["accel", "disp", "vel"],
    delta_t=0.01,
)

# --8<-- [end:recorder]

# %% [markdown]
# ## Establish gravity and run the frequency sweep

# %%
# --8<-- [start:analysis]
gravity = model.analysis.gravity()
dynamic = model.analysis.dynamic(final_time=DYNAMIC_FINAL_TIME)

model.process.add_step(gravity, "Establish gravity")
model.process.add_step(uniform_excitation, "Apply the base excitation")
model.process.add_step(response_recorder, "Record the soil response")
model.process.add_step(dynamic, "Run the frequency sweep")
# --8<-- [end:analysis]


# %% [markdown]
# ## Run and read the surface acceleration

# %%
if export_tcl:
    output = Path("example_outputs/partitioned_layered_soil_domain").resolve()
    output.mkdir(parents=True, exist_ok=True)
    model.set_results_folder((output / "results").as_posix())
    tcl_file = output / "partitioned_layered_soil_domain.tcl"
    model.export_to_tcl(filename=str(tcl_file))
    print(f"Exported {tcl_file}")
    if ranks == 0 and os.environ.get("FEMORA_OPENSEES"):
        runtime.run(tcl_file, executable=os.environ["FEMORA_OPENSEES"], cwd=output)
else:
    # --8<-- [start:run]
    results = model.run()
    with results.open() as response:
        surface = response.nearest_point((0, 0, 0), tolerance=1e-6)
        time = response.times
        acceleration = response.point_history("acceleration", surface, component="x")
        corner = response.nearest_point((DOMAIN_WIDTH / 2, DOMAIN_WIDTH / 2, 0), tolerance=1e-6)
        corner_acceleration = response.point_history("acceleration", corner, component="x")
    print(f"Peak relative acceleration = {max(abs(acceleration)):.3f} m/s²")
    # --8<-- [end:run]


# %% [markdown]
# ## Compare the center and corner, then calculate amplification
# The recorder gives motion relative to the base. Add the input acceleration
# before dividing the surface spectrum by the base spectrum.

# %%
if not export_tcl:
    # --8<-- [start:transfer]
    difference = np.max(np.abs(acceleration - corner_acceleration))
    print(f"Maximum center-to-corner difference = {difference:.3e} m/s²")

    base_time = np.loadtxt(motion_directory / "FrequencySweep.time")
    base_motion = np.loadtxt(motion_directory / "FrequencySweep.acc") * GRAVITY
    base = np.interp(time, base_time, base_motion)
    absolute = acceleration + base

    dt = np.mean(np.diff(time))
    frequency = np.fft.rfftfreq(len(time), dt)
    base_amplitude = np.abs(np.fft.rfft(base))
    surface_amplitude = np.abs(np.fft.rfft(absolute))

    # Exclude frequencies with very little input energy.
    band = (frequency <= 22) & (base_amplitude > 0.001 * base_amplitude.max())
    frequency = frequency[band]
    amplification = surface_amplitude[band] / base_amplitude[band]
    peak = np.argmax(amplification)
    print(f"Peak amplification = {amplification[peak]:.2f} at {frequency[peak]:.3f} Hz")
    # --8<-- [end:transfer]

# %% [markdown]
# ## Save a movie (optional)
# Set WRITE_VIDEO to True to render the recorded displacements.

# %%
WRITE_VIDEO = False
if not export_tcl and WRITE_VIDEO:
    # --8<-- [start:movie]
    with results.open() as response:
        mesh = response.mesh()
        elevation = mesh.cell_centers().points[:, 2]
        mesh.cell_data["Soil"] = np.digitize(elevation, [-8.0, -2.0])
        movie = response.deformation_renderer()
        movie.deform_by("displacement", scale=15)
        movie.color_by(
            "Soil", location="cell", categories=True,
            cmap=["#315c6d", "#c59652", "#b65f3a"], show_scalar_bar=False,
        )
        movie.style_mesh(show_edges=True, edge_color="#26363b")
        movie.set_view(background="#f6f4ef")
        frame_rate = 1.0 / (2 * np.mean(np.diff(response.times)))
        movie.write(results.output_dir / "response.mp4", stride=2, frame_rate=frame_rate)
    # --8<-- [end:movie]
