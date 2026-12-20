---
title: Rotated Two-Pile Bent
icon: material/file-document-outline
---

# Rotated Two-Pile Bent

This example models a two-pile aluminum bent, two hollow piles joined by a
solid cap, standing in a block of nonlinear soil that is shaken at its base
along global x. The bent is turned about the vertical axis to one of four
angles: 0 degrees (the bent's plane along the shaking), 30, 60 or 90 degrees
(across the shaking). The motion stays along global x, and the results are
compared with measurements from a shaking test of a bent at each of the four
angles.

The piles' yield strength is 255 MPa at 0 and 90 degrees and 130 MPa at 30 and
60 degrees, so the four cases differ in strength as well as in angle. Each
angle is a separate run: set `ANGLE` in the script to 0, 30, 60 or 90 and run
it once per angle.

## Model

=== "3D view"

    <div class="femora-embed">
      <iframe src="../../assets/viewer/viewer.html?scene=../scenes/bent-basin-mesh.js&amp;data=../examples/rotated-two-pile-bent/mesh.json"
              title="Interactive mesh of the rotated two-pile bent and soil"
              style="height:460px" loading="lazy"></iframe>
    </div>

    Choose an angle to rotate the piles and cap about global z. Lower the soil
    opacity or cut at y = 0 to see the embedded piles. These controls change
    only the illustration; each analysis angle remains a separate example run.

=== "Dimensions"

    ![Rotated two-pile bent geometry schematic](../assets/examples/rotated-two-pile-bent/model.svg)

The domain is a 30 m by 30 m soil block extending 28 m deep. Standard brick
elements (`stdBrick`) use 1 m horizontal spacing. Vertically, the mesh has
7 elements from -28 to -14.3 m, 13 from -14.3 to -1 m, and one from -1 to 0 m.
All three parts use a drained, pressure-dependent multi-yield soil material.
The boundaries enforce laminar shear-box kinematic constraints
along depth, simulating a physical shaking box.

The structure consists of:

- **Piles:** two hollow aluminum piles at $x = \pm 3.809\text{ m}$ (before the
  bent is turned), from $z = -14.3$ to $+5.6\text{ m}$, each made of 22
  displacement-based beam elements with a `PDelta` transformation. The fiber
  section has $E = 68.9\text{ GPa}$, outer radius $0.4953\text{ m}$ and inner
  radius $0.449072\text{ m}$. The mass per length is the aluminum's below the
  ground and $909\text{ kg/m}$ above it.
- **Cap:** a solid aluminum block of brick elements,
  $11.44 \times 6.24 \times 3.38\text{ m}$, from $z = 3.9$ to $7.28\text{ m}$.
- **Interfaces:** the piles are tied to the soil below $z = -1\text{ m}$ and to
  the cap. The top 1 m of soil is not tied to the piles.

The soil has 5.47% Uniform damping over 0.541-8.46 Hz, and the pile/cap
region 6% Uniform damping over 0.5-15 Hz. These are prescribed model
parameters, not values calibrated by this example.

## Base Excitation and Analysis Stages

The base is shaken along global $x$ by a recorded acceleration with a peak of
$0.286\text{ g}$.

The analysis states what each stage is for; Femora decides how:

1. **Settle soil:** the soil alone comes to rest under its weight with its
   material in the elastic stage. The piles and cap are not in the model yet:
   their first action is their activation, so they start inactive.
2. **Install piles and cap:** the bent is activated on the settled soil. It
   starts stress-free, and the interfaces tie it to the soil and the cap from
   this moment, without force.
3. **Balance soil and bent:** the model comes to rest with the bent's weight,
   then the soil switches to its own law and comes to rest again. The weight
   is held and the clock is reset to 0 s.
4. **Shake:** the 50 s base motion, explicitly, at 0.9 of the stable step
   Femora computes.

Femora brings the model to rest by dynamic relaxation and stops a stage that
does not reach equilibrium.

Recorded displacements under uniform base excitation represent motion relative
to the moving base. Raw histories retain the initial offset from gravity
settlement.

## Model Construction

The tabs below present the core model construction blocks from
`rotated_two_pile_bent.py`.

=== "1. Soil"

    Construct the three soil mesh parts using standard brick elements and
    one pressure-dependent multi-yield material throughout.

    ```python
    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:soil"
    ```

=== "2. Piles"

    Define the hollow circular fiber section and the `PDelta` transformation,
    build the buried part of both piles, and couple it to the soil below
    -1 m. The upper 1 m of soil is not coupled to the piles.

    ```python
    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:piles"
    ```

=== "3. Cap"

    Build the elevated solid cap with brick elements and the piles above the
    ground, tie the piles to the cap, and rotate the bent about the vertical
    axis by `ANGLE`.

    ```python
    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:cap"
    ```

=== "4. Assembly"

    Assemble the bent and the soil, tie the soil's sides with a laminar
    boundary, and fix its base.

    ```python
    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:assembly"
    ```

=== "5. Excitation and Recorders"

    Define the base motion and the uniform-excitation pattern, which the process
    adds after gravity. Record the motion of the whole model and the end forces
    of every member of the structural region, both as VTKHDF files.

    ```python
    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:excitation"
    ```

=== "6. Stages and run"

    Settle the soil, install the bent, balance both, and shake. Each angle runs
    in its own folder.

    ```python
    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:analysis"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:run"
    ```

## Results

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js"></script>

Each angle was run once for the full 50 s, and the plots compare the 10-40 s
of strong shaking with the shake-table measurements. Recorded accelerations
are relative to the base, so the base record is added back before comparing.

=== "Free-Field Soil Response"

    <femora-plot src="../../assets/examples/rotated-two-pile-bent/free_field.json" name="soil_ax_soilTop_global" size="full" legend="only">Legend of the free-field plots.</femora-plot>
    <div class="plot-row plot-cols-2">
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/free_field.json" name="soil_ax_soilTop_global" size="full" height="200" decimals="2" legend="none">Soil acceleration at 0.5 m depth.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/free_field.json" name="soil_ax_fixSoil_global" size="full" height="200" decimals="2" legend="none">Soil acceleration at 2.6 m depth.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/free_field.json" name="soil_ax_tipSoil_global" size="full" height="200" decimals="2" legend="none">Soil acceleration at 5.88 m depth.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/free_field.json" name="soil_ax_soilBottom_global" size="full" height="200" decimals="2" legend="none">Soil acceleration at 21 m depth.</femora-plot>
    </div>

=== "Bent-Top Acceleration"

    <femora-plot src="../../assets/examples/rotated-two-pile-bent/bent_top.json" name="bent_000_x" size="full" legend="only">Legend of the bent-top plots.</femora-plot>
    <div class="plot-row plot-cols-4 plot-titles"><span>0°</span><span>30°</span><span>60°</span><span>90°</span></div>
    <div class="plot-row plot-cols-4">
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/bent_top.json" name="bent_000_x" size="full" height="260" decimals="2" legend="none">Bent-top acceleration along the bent's local x at 0 degrees.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/bent_top.json" name="bent_030_x" size="full" height="260" decimals="2" legend="none">Bent-top acceleration along the bent's local x at 30 degrees.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/bent_top.json" name="bent_060_x" size="full" height="260" decimals="2" legend="none">Bent-top acceleration along the bent's local x at 60 degrees.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/bent_top.json" name="bent_090_x" size="full" height="260" decimals="2" legend="none">Bent-top acceleration along the bent's local x at 90 degrees.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/bent_top.json" name="bent_000_y" size="full" height="260" decimals="2" legend="none">Bent-top acceleration along the bent's local y at 0 degrees.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/bent_top.json" name="bent_030_y" size="full" height="260" decimals="2" legend="none">Bent-top acceleration along the bent's local y at 30 degrees.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/bent_top.json" name="bent_060_y" size="full" height="260" decimals="2" legend="none">Bent-top acceleration along the bent's local y at 60 degrees.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/bent_top.json" name="bent_090_y" size="full" height="260" decimals="2" legend="none">Bent-top acceleration along the bent's local y at 90 degrees.</femora-plot>
    </div>

=== "Pile Bending Moments"

    <femora-plot src="../../assets/examples/rotated-two-pile-bent/moments.json" name="moment_000_Myy" size="full" legend="only">Legend of the moment plots.</femora-plot>
    <div class="plot-row plot-cols-4 plot-titles"><span>0°</span><span>30°</span><span>60°</span><span>90°</span></div>
    <div class="plot-row plot-cols-4">
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/moments.json" name="moment_000_Mxx" size="full" height="364" decimals="0" legend="none">Left-pile moment about the bent's local x at 0 degrees.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/moments.json" name="moment_030_Mxx" size="full" height="364" decimals="0" legend="none">Left-pile moment about the bent's local x at 30 degrees.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/moments.json" name="moment_060_Mxx" size="full" height="364" decimals="0" legend="none">Left-pile moment about the bent's local x at 60 degrees.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/moments.json" name="moment_090_Mxx" size="full" height="364" decimals="0" legend="none">Left-pile moment about the bent's local x at 90 degrees.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/moments.json" name="moment_000_Myy" size="full" height="364" decimals="0" legend="none">Left-pile moment about the bent's local y at 0 degrees.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/moments.json" name="moment_030_Myy" size="full" height="364" decimals="0" legend="none">Left-pile moment about the bent's local y at 30 degrees.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/moments.json" name="moment_060_Myy" size="full" height="364" decimals="0" legend="none">Left-pile moment about the bent's local y at 60 degrees.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/moments.json" name="moment_090_Myy" size="full" height="364" decimals="0" legend="none">Left-pile moment about the bent's local y at 90 degrees.</femora-plot>
    </div>

These comparisons show the model's remaining differences from the
experiment, not exact agreement or complete validation.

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

    On one NVIDIA H200 an angle takes under 15 minutes.

=== "Distributed computing"

    With an MPI-enabled build of the solver, replace the run line in step 6
    with the model export.

    ```python
    model.export("rotated_two_pile_bent.femorax.h5")
    ```

    Launch four processes from the folder containing the exported model.

    ```bash
    mpiexec -n 4 femorax run rotated_two_pile_bent.femorax.h5
    ```

    The solver cuts the model into one piece per process and keeps each pile
    in one piece with the soil it is tied to. You can change the process
    count without exporting again.

??? example "View the complete Python script"
    ```python
    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:configuration"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:soil"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:piles"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:cap"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:assembly"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:excitation"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:analysis"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:run"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:accelerations"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:moments"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:plot"
    ```
