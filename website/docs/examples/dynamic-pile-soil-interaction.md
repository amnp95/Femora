---
title: Boundary Effects in Dynamic Pile-Soil Interaction
icon: material/file-document-outline
---

# Boundary Effects in Dynamic Pile-Soil Interaction

A ground-motion pulse excites a pile and its head mass. Waves travel through
the soil, reach the edge of the finite model, and may return to the pile.
This example compares fixed faces, perfectly matched layers (PML) and strongly
damped Rayleigh layers to show how the outer boundary changes the pile's later
motion. The pile, physical soil and incoming wave are identical in every case.
Set `BOUNDARY` in the script to `"Fixed"`, `"PML"` or `"Rayleigh"` and run it
once per boundary.

## Model

=== "3D view"

    <div class="femora-embed">
      <iframe src="../../assets/viewer/viewer.html?scene=../scenes/soil-structure-pml.js&amp;data=../examples/dynamic-pile-soil-interaction/mesh.json"
              title="Interactive mesh of the pile, the soil, the DRM layer and each absorbing boundary"
              style="height:460px" loading="lazy"></iframe>
    </div>

    Choose a boundary to see its absorbing layer, and lower the soil opacity
    to see the pile. Select a region in the list to hide or show it.

=== "Dimensions"

    <div class="femora-boundary-schematic">
    --8<-- "website/docs/assets/examples/dynamic-pile-soil-interaction/model.svg"
    </div>

The schematic is drawn to scale with the PML; the dashed line marks where the
five Rayleigh layers end instead. The outer element layer of the physical soil
is the DRM layer, and the absorbing layer surrounds it. Fixities are
applied at the exterior side and base faces, outside the absorbing elements.
The ground surface remains free. In the `Fixed` case, the absorbing layer is
omitted and the exterior faces of the finite soil domain are constrained.

The physical model contains a two-layer elastic soil domain and an embedded
beam-column pile carrying a lumped mass at its head. The embedded interface
transfers motion and force between the pile and the surrounding brick
elements. The physical soil is undamped in all three analyses. Additional
Rayleigh damping, where used, is assigned only to the absorbing regions.

The soil box is 16 m long, 6 m wide, and 8 m deep. Its upper 2 m have a shear
wave velocity of 190 m/s; the lower 6 m have a velocity of 240 m/s. The pile
extends from 5 m below the ground to a head mass 2 m above it. Its 16 beam
elements carry a density of 2,400 kg/m3 besides the 25 t head mass. The
analysis runs for 12 seconds, explicitly, at 0.9 of the stable time step.

## Apply The Same Incident Wave

The starting motion is a Ricker pulse prescribed at the ground surface. Femora
first deconvolves that target through the two-layer soil profile to obtain the
corresponding incident motion. It then creates an H5DRM load around the
physical domain. This supplies the same incoming wave field to every boundary
case.

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js"></script>

<femora-plot src="../../assets/examples/dynamic-pile-soil-interaction/incident.json" name="incident" size="wide" decimals="3">Surface target and the deconvolved incident acceleration.</femora-plot>

## Change Only The Outer Boundary

- `Fixed` constrains the exterior side and bottom faces. Waves reflect from
  these faces, providing the baseline response.
- `PML` adds three layers of PML elements to attenuate outgoing waves. PML
  already provides attenuation through its formulation: extra Rayleigh
  damping is not required to make it an absorber. This particular run includes
  a supplementary 10% Rayleigh damping target in the PML region.
- `Rayleigh` adds five layers of ordinary elastic elements with a strong
  95% Rayleigh damping target. Those elements do not have a PML formulation;
  their added damping is what dissipates outgoing-wave energy.

The additional damping is outside the physical soil so that it removes energy
in the numerical absorbing region rather than damping the pile's surrounding
soil directly. The two absorber settings are not equivalent. In particular,
PML's 10% supplementary damping is not its total attenuation, and neither
Rayleigh target is a constant damping ratio at every frequency.

PML and Rayleigh therefore add cells outside the physical soil mesh; they do
not replace or reshape the physical domain. Each case writes to its own output
folder.

## Model Construction

The tabs below present the model construction blocks from
`dynamic_pile_soil_interaction.py`.

=== "1. Soil"

    Create two undamped elastic soil layers from their shear wave velocities
    and densities, and mesh each with uniform brick elements.

    ```python
    --8<-- "examples/soil_structure_interaction/dynamic_pile_soil_interaction.py:soil"
    ```

=== "2. Pile"

    Define the elastic pile section and its beams, couple the pile to both
    soil layers with an embedded interface, and add the head mass along x.

    ```python
    --8<-- "examples/soil_structure_interaction/dynamic_pile_soil_interaction.py:pile"
    ```

=== "3. Boundary"

    Add the absorbing layers chosen by `BOUNDARY`, assemble the model, and fix
    the exterior faces. PML nodes carry nine degrees of freedom, so their
    fixity lists nine flags.

    ```python
    --8<-- "examples/soil_structure_interaction/dynamic_pile_soil_interaction.py:boundary"
    ```

=== "4. Wave Field and Recorder"

    Apply the DRM wave field and record displacement, velocity and
    acceleration of the whole model as one VTKHDF file.

    ```python
    --8<-- "examples/soil_structure_interaction/dynamic_pile_soil_interaction.py:loading"
    ```

=== "5. Incoming Wave"

    Deconvolve the surface pulse through the two layers and write the DRM
    file the wave field reads.

    ```python
    --8<-- "examples/soil_structure_interaction/dynamic_pile_soil_interaction.py:drm"
    ```

=== "6. Stage and Run"

    Apply the wave field, start the recorder, and shake the pile for 12 s.

    ```python
    --8<-- "examples/soil_structure_interaction/dynamic_pile_soil_interaction.py:analysis"

    --8<-- "examples/soil_structure_interaction/dynamic_pile_soil_interaction.py:run"
    ```

## Results

Each boundary was run once for the full 12 s.

<femora-plot src="../../assets/examples/dynamic-pile-soil-interaction/boundaries.json" name="head_x" size="full" legend="only">Legend of the boundary plots.</femora-plot>
<femora-plot src="../../assets/examples/dynamic-pile-soil-interaction/boundaries.json" name="head_x" size="full" height="260" decimals="2" legend="none">Pile-head x displacement for the three boundaries.</femora-plot>
<div class="plot-row plot-cols-2">
<femora-plot src="../../assets/examples/dynamic-pile-soil-interaction/boundaries.json" name="ground_x" size="full" height="220" decimals="3" legend="none">Ground x displacement 4 m from the pile.</femora-plot>
<femora-plot src="../../assets/examples/dynamic-pile-soil-interaction/boundaries.json" name="ground_z" size="full" height="220" decimals="3" legend="none">Ground z displacement 4 m from the pile.</femora-plot>
</div>

The movie plays the three runs side by side over their first 3 s. Each panel is
the section at y = 0, colored by the soil's x displacement, with the pile and
its head mass drawn at 150 times their displacement; the cursor below follows
the pile-head histories. The color range stops at 0.5 mm, so the incoming pulse exceeds it
while it passes and the waves that return from the boundaries stay visible.

<div class="femora-video">
  <video controls preload="none" aria-label="Section of the soil and pile for fixed faces, the PML and Rayleigh layers, played together">
    <source src="../../assets/examples/dynamic-pile-soil-interaction/boundaries.mp4" type="video/mp4">
  </video>
</div>

The first peaks agree within 2 %, at about 8.7 mm: the pulse reaches the
pile before any reflection returns. With fixed faces the pile then keeps
oscillating at nearly constant amplitude, because the reflected waves have
nowhere to go in the undamped soil. The Rayleigh layers return part of each
wave, so the pile still moves 5.2 mm between 2 and 4 s and 1.1 mm after 8 s.
The PML lets the waves leave: after 8 s the pile moves less than 0.1 mm.

Faster decay alone does not show that a boundary reproduces an unbounded soil
domain. As a separate check, not part of this script, the same pile was run in
a box three times as long and six times as wide with the same PML. Over the
whole 12 s the pile head differs from the wider box's by at most 6 % of its
peak with the PML, 41 % with the Rayleigh layers and 111 % with fixed faces.

## Parallel execution

=== "CPU threads"

    On a single computer, check which solver Femora will use.

    ```python
    import femora as fm

    fm.info()
    ```

    If the report shows OpenMP, give the run line in step 6 a thread count.
    The threads share one mesh and write one recorder file.

    ```python
    results = model.run(output_dir=OUTPUT, threads=16)
    ```

    Leave out `threads` to use the solver's default.

=== "GPU"

    With a GPU build of the solver, `fm.info()` names the GPU backend on its
    `model.run()` line, and step 6 runs on the GPU unchanged. To use a build
    that is not installed with Femora, set `FEMORA_FEMORAX` to its executable
    before starting Python.

    ```bash
    export FEMORA_FEMORAX=/path/to/femorax
    ```

    On one NVIDIA H200 the `PML` case takes under 3 minutes.

=== "Distributed computing"

    With an MPI-enabled build of the solver, the `Fixed` and `Rayleigh` cases
    can run on several processes. Replace the run line in step 6 with the
    model export.

    ```python
    model.export("dynamic_pile_soil_interaction.femorax.h5")
    ```

    Launch four processes from the folder containing the exported model.

    ```bash
    mpiexec -n 4 femorax run dynamic_pile_soil_interaction.femorax.h5
    ```

    The solver cuts the model into one piece per process and keeps the pile
    in one piece with the soil it is tied to. PML elements run in one process
    for now, so the `PML` case uses threads or a GPU.

??? example "Run the same model with OpenSees"
    The script stays as it is except for one line. In step 6, replace the run
    line with the Tcl export, and leave out the code that reads the results.

    ```python
    # In place of: results = model.run(output_dir=OUTPUT)
    model.export_to_tcl("pile.tcl")
    ```

    Run OpenSees with VTKHDF support in the same directory.

    ```bash
    OpenSees pile.tcl
    ```

    The Tcl file runs Femora's default OpenSees procedure for the dynamic
    stage: Newmark with Newton at the time step of the wave field, 0.001 s,
    with the UmfPack solver. In one process the `PML` case takes about 11 s
    per step, so its 12,000 steps take more than a day.

    To run on several processes with OpenSeesMP, partition the model in
    step 3. Set `num_partitions=8` in the absorber call of the chosen
    boundary, and add it to the section of the soil and the pile.

    ```python
    model.interface.boundary.absorber(
        num_layers=3, num_partitions=8, partition_algo="kd-tree", geometry="Rectangular",
        boundary_type="PML", rayleigh_damping=0.10, match_damping=False,
    )
    model.assembler.create_section(meshparts=["soft_layer", "stiff_layer", "pile"], num_partitions=8)
    ```

    The Tcl file then uses the MUMPS solver. The `PML` and `Rayleigh` cases
    run on 16 processes, 8 for the soil and pile and 8 for the absorber. The
    `Fixed` case has no absorber and runs on 8.

    ```bash
    mpiexec -n 16 OpenSeesMP pile.tcl
    ```

??? example "View the complete Python script"
    ```python
    --8<-- "examples/soil_structure_interaction/dynamic_pile_soil_interaction.py:configuration"

    --8<-- "examples/soil_structure_interaction/dynamic_pile_soil_interaction.py:soil"

    --8<-- "examples/soil_structure_interaction/dynamic_pile_soil_interaction.py:pile"

    --8<-- "examples/soil_structure_interaction/dynamic_pile_soil_interaction.py:boundary"

    --8<-- "examples/soil_structure_interaction/dynamic_pile_soil_interaction.py:loading"

    --8<-- "examples/soil_structure_interaction/dynamic_pile_soil_interaction.py:drm"

    --8<-- "examples/soil_structure_interaction/dynamic_pile_soil_interaction.py:analysis"

    --8<-- "examples/soil_structure_interaction/dynamic_pile_soil_interaction.py:run"

    --8<-- "examples/soil_structure_interaction/dynamic_pile_soil_interaction.py:response"
    ```
