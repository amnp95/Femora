---
title: Two-Pile Bent Under DRM Excitation
icon: material/file-document-outline
---

# Two-Pile Bent Under DRM Excitation

Two embedded piles support an elevated connecting beam and a mass at its
center. A ground-motion pulse travels through the soil and excites the bent.
We will build this connected frame, couple both piles to the soil, and follow
how the incoming wave moves the frame and bends the piles.

If you are new to embedded pile interfaces, start with the
[laterally loaded pile](laterally-loaded-pile.md). The
[dynamic single-pile example](dynamic-pile-soil-interaction.md) introduces the
wave-loading and absorbing-boundary setup used here.

## Model

=== "3D view"

    <div class="femora-embed">
      <iframe src="../../assets/viewer/viewer.html?scene=../scenes/soil-structure-pml.js&amp;data=../examples/two-pile-bent-drm/mesh.json"
              title="Interactive mesh of the bent, the soil, the DRM layer and the PML"
              style="height:460px" loading="lazy"></iframe>
    </div>

    Lower the soil opacity to see the piles below the ground. Select a region
    in the list to hide or show it.

=== "Dimensions"

    ![Section and plan of the two-pile bent, the soil box, the DRM layer and the PML, to scale](../assets/examples/two-pile-bent-drm/model.svg){ style="display: block; width: 100%; max-width: 920px; margin: 0 auto;" }

The physical soil box is 16 m long, 6 m wide, and 8 m deep. It uses homogeneous
elastic soil with Young's modulus 200 MPa, Poisson's ratio 0.4, and density
2,100 kg/m3. Bricks have 0.5 m spacing, giving 32 by 12 by 16 cells.
No material damping is assigned to the physical soil.

The piles lie at `x = -2.5` m and `x = +2.5` m, with `y = 0`. Both extend from
`z = -5` m to `z = +3` m. Each has 16 beam-column elements and a circular
0.75 m diameter elastic section. Two connecting beam segments, of five elements
each, meet at `(0, 0, 3)` m. At this joint, we assign a 25,000 kg nodal mass to
represent lateral inertia in the x direction. The beams themselves carry a
density of 2,400 kg/m3, about 12 t above the ground, with their rotary inertia.
The connecting beam uses the same section as the piles and can bend; it is not a
rigid cap.

The beam ends share structural nodes with the pile heads, so the structure
forms one connected frame. To transfer motion and load between that frame and
the soil, we couple the buried pile surfaces with embedded beam-solid interfaces.
The above-ground portions remain free of soil coupling.

Because the soil box is finite, outgoing waves would otherwise reflect from
its edges and return to the bent. We surround the sides and base with four
layers of perfectly matched layer (PML) elements, outside the DRM loading layer.
We also assign 5% supplementary Rayleigh damping to the PML region, without
matching the undamped physical soil. This is an additional numerical damping
choice, not a requirement of PML. The 5% target
applies at the Rayleigh calibration frequencies (0.2 and 20 Hz); damping varies
with frequency. We fix the PML's exterior faces and leave the ground surface
free. These absorbing
elements are a numerical boundary, not another physical soil layer.

## The Incoming Motion

To excite this model, we start with a Ricker acceleration pulse prescribed
at the ground surface. To obtain the incoming wave that produces this pulse,
we use a soil column with the same properties and depth as the 3D model, over
a stiff elastic half-space, and deconvolve the surface pulse through it.

The domain reduction method (DRM) applies this incoming field along a layer
near the edge of the soil mesh. Here the wave travels vertically, with motion
in the x direction. The input calculation contains soil but no piles: it
describes the ground motion before the structure disturbs it. For the
deconvolution step, see
[Deconvolved Ricker-Wave Site Response](deconvolved-ricker-site-response.md).

## Model Construction

The tabs below present the model construction blocks from
`two_pile_bent_drm.py`.

=== "1. Soil"

    Start with homogeneous elastic soil and a uniform brick mesh. The same
    bounds and spacing are used when writing the DRM file, so the load
    coordinates agree with the model boundary.

    ```python
    --8<-- "examples/soil_structure_interaction/two_pile_bent_drm.py:soil"
    ```

=== "2. Bent"

    Define the circular section, create the two vertical piles and the two
    horizontal beam segments, couple each buried pile to the soil with an
    embedded beam-solid interface, and add the x-direction mass at the beam's
    center. Assembly merges the coincident structural endpoints, making one
    connected bent rather than four independent lines.

    ```python
    --8<-- "examples/soil_structure_interaction/two_pile_bent_drm.py:bent"
    ```

=== "3. Boundary"

    Add the PML shell and assemble the soil and bent. Fix only the outside
    faces, so waves can travel from the soil into the absorber before reaching
    a constrained boundary. PML nodes carry nine degrees of freedom.

    ```python
    --8<-- "examples/soil_structure_interaction/two_pile_bent_drm.py:boundary"
    ```

=== "4. Wave Field and Recorder"

    Apply the DRM wave field and record displacement, velocity, acceleration
    and the beams' end forces as one VTKHDF file.

    ```python
    --8<-- "examples/soil_structure_interaction/two_pile_bent_drm.py:loading"
    ```

=== "5. Incoming Wave"

    Deconvolve the surface pulse and write the DRM file on a grid matching the
    soil mesh.

    ```python
    --8<-- "examples/soil_structure_interaction/two_pile_bent_drm.py:drm"
    ```

=== "6. Stage and Run"

    Apply the wave field, start the recorder, and shake the bent for 4 s.

    ```python
    --8<-- "examples/soil_structure_interaction/two_pile_bent_drm.py:analysis"

    --8<-- "examples/soil_structure_interaction/two_pile_bent_drm.py:run"
    ```

## Results

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js"></script>

The run covers the full 4 s. The first plot shows the x displacement of the
two pile heads and the beam center; the two below show, along both piles, the
largest and smallest x displacement and bending moment about y over the run.

<femora-plot src="../../assets/examples/two-pile-bent-drm/response.json" name="heads" size="full" legend="only">Legend of the head histories.</femora-plot>
<femora-plot src="../../assets/examples/two-pile-bent-drm/response.json" name="heads" size="full" height="240" decimals="2" legend="none" style="--plot-width: 70%">X displacement of the left pile head, the beam center and the right pile head.</femora-plot>
<femora-plot src="../../assets/examples/two-pile-bent-drm/response.json" name="displacement" size="full" legend="only">Legend of the pile envelopes.</femora-plot>
<div class="plot-row plot-cols-2" style="max-width: 75%; margin: 0 auto">
<femora-plot src="../../assets/examples/two-pile-bent-drm/response.json" name="displacement" size="full" height="360" decimals="2" legend="none">Largest and smallest x displacement along both piles.</femora-plot>
<femora-plot src="../../assets/examples/two-pile-bent-drm/response.json" name="moment" size="full" height="360" decimals="0" legend="none">Largest and smallest bending moment about y along both piles.</femora-plot>
</div>

The movie shows the run in 3D: the back half of the physical soil, cut at
y = 0 and colored by its x displacement, with the piles, the beam and the
mass. Every displacement is magnified 150 times; the PML is not shown.

<div class="femora-video">
  <video controls preload="none" aria-label="Soil, piles, beam and mass of the two-pile bent during the DRM wave, in 3D">
    <source src="../../assets/examples/two-pile-bent-drm/bent-motion.mp4" type="video/mp4">
  </video>
</div>

All three locations reach their largest displacement at 0.23 s, about
7.8 mm. The two pile heads move almost together, consistent with the symmetric
bent and the vertically incident wave, and the beam center follows with a
slightly larger peak (7.87 mm against 7.79 mm). Similar motion does not make
the connecting beam rigid; it remains an elastic part of the model. The soil
comes to rest within about 1 s, as the waves leave through the PML. The bent
keeps swaying at about 5.9 Hz: it has no damping of its own, and its sway
decays only as the piles pass energy to the soil, by about a fifth every half
second, to 2 mm in the last half second.

The bending moment reaches about 258 kN m at the ground surface and 242 kN m
at the pile heads, where the beam joins the piles, and changes sign about
halfway up the free length, as in a frame with stiff joints. Below the ground
it falls to about a tenth of its peak 2.5 m down. Above the ground the plot
shows the beams' end moments, which agree at every node. Below the ground the
embedded interfaces apply moments at the pile nodes, so the two beams that meet
at a node carry slightly different end moments; there the plot shows each
beam's moment at its middle. An envelope combines extremes reached at different
times; it is not a deformed shape or a moment diagram at one instant.

## Parallel execution

PML elements run in one process for now, so this example runs on CPU threads
or one GPU.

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

    On one NVIDIA H200 the run takes about a minute.

??? example "Run the same model with OpenSees"
    The script stays as it is except for three lines. In step 6, replace the
    run line with the Tcl export, and leave out the code that reads the
    results.

    ```python
    # In place of: results = model.run(output_dir=OUTPUT)
    model.export_to_tcl("bent.tcl")
    ```

    The model needs OpenSeesMP. In one process, OpenSees' default direct
    solver, UmfPack, runs out of memory at the first step. Partition the
    model in step 3: set `num_partitions=8` in the absorber call, and add it
    to the section of the soil, piles and beam.

    ```python
    model.interface.boundary.absorber(
        num_layers=4, num_partitions=8, partition_algo="kd-tree", geometry="Rectangular",
        boundary_type="PML", rayleigh_damping=0.05, match_damping=False,
    )
    model.assembler.create_section(
        meshparts=["soil", "pile_left", "pile_right", "cap_left", "cap_right"], num_partitions=8,
    )
    ```

    Run the Tcl file on 16 processes, 8 for the soil and the bent and 8 for
    the PML, with an OpenSeesMP build that supports VTKHDF.

    ```bash
    mpiexec -n 16 OpenSeesMP bent.tcl
    ```

    The Tcl file runs Femora's default OpenSees procedure for the dynamic
    stage: Newmark with Newton at the time step of the wave field, 0.001 s,
    with the MUMPS solver.

??? example "View the complete Python script"
    ```python
    --8<-- "examples/soil_structure_interaction/two_pile_bent_drm.py:configuration"

    --8<-- "examples/soil_structure_interaction/two_pile_bent_drm.py:soil"

    --8<-- "examples/soil_structure_interaction/two_pile_bent_drm.py:bent"

    --8<-- "examples/soil_structure_interaction/two_pile_bent_drm.py:boundary"

    --8<-- "examples/soil_structure_interaction/two_pile_bent_drm.py:loading"

    --8<-- "examples/soil_structure_interaction/two_pile_bent_drm.py:drm"

    --8<-- "examples/soil_structure_interaction/two_pile_bent_drm.py:analysis"

    --8<-- "examples/soil_structure_interaction/two_pile_bent_drm.py:run"

    --8<-- "examples/soil_structure_interaction/two_pile_bent_drm.py:response"
    ```
