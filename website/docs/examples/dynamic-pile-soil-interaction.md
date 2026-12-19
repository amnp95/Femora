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

<div class="femora-boundary-schematic">
<svg viewBox="0 0 920 500" role="img" aria-labelledby="dynamic-pile-title dynamic-pile-desc">
  <title id="dynamic-pile-title">Dynamic pile-soil boundary study</title>
  <desc id="dynamic-pile-desc">Cross-section of a pile in two soil layers with a DRM loading boundary and absorbing layers on the sides and base.</desc>
  <defs>
    <marker id="wave-arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
      <path d="M0,0 L8,4 L0,8 Z" fill="var(--md-accent-fg-color)" />
    </marker>
  </defs>

  <!-- Fixed exterior faces bound the absorbing elements. -->
  <line x1="90" y1="105" x2="90" y2="465" class="schematic-outer-fixity" />
  <line x1="830" y1="105" x2="830" y2="465" class="schematic-outer-fixity" />
  <line x1="90" y1="465" x2="830" y2="465" class="schematic-outer-fixity" />

  <!-- Absorbing elements exist inside the fixed lateral and base faces. -->
  <rect x="90" y="105" width="65" height="295" class="schematic-absorber" />
  <rect x="765" y="105" width="65" height="295" class="schematic-absorber" />
  <rect x="90" y="400" width="740" height="65" class="schematic-absorber" />

  <!-- A one-element DRM layer surrounds the inner soil on sides and base. -->
  <rect x="155" y="105" width="50" height="245" class="schematic-drm-layer" />
  <rect x="715" y="105" width="50" height="245" class="schematic-drm-layer" />
  <rect x="155" y="350" width="610" height="50" class="schematic-drm-layer" />

  <!-- The inner physical soil. -->
  <rect x="205" y="105" width="510" height="75" class="schematic-soil-upper" />
  <rect x="205" y="180" width="510" height="170" class="schematic-soil-lower" />

  <line x1="460" y1="63" x2="460" y2="325" class="schematic-pile" />
  <rect x="436" y="42" width="48" height="28" rx="3" class="schematic-mass" />

  <!-- Small wave fronts radiate from several elevations along the pile. -->
  <path d="M450 150 C430 146, 414 148, 394 157" class="schematic-wave" />
  <path d="M470 150 C490 146, 506 148, 526 157" class="schematic-wave" />
  <path d="M450 215 C428 211, 410 214, 388 225" class="schematic-wave" />
  <path d="M470 215 C492 211, 510 214, 532 225" class="schematic-wave" />
  <path d="M450 280 C430 277, 414 281, 394 292" class="schematic-wave" />
  <path d="M470 280 C490 277, 506 281, 526 292" class="schematic-wave" />

  <text x="460" y="30" text-anchor="middle" class="schematic-label">Pile-head mass</text>
  <text x="475" y="94" class="schematic-label">Pile</text>
  <text x="220" y="137" class="schematic-label">Upper soil: Vs = 190 m/s</text>
  <text x="220" y="210" class="schematic-label">Lower soil: Vs = 240 m/s</text>
  <text x="460" y="382" text-anchor="middle" class="schematic-drm-label">One-element DRM layer</text>
  <text x="460" y="440" text-anchor="middle" class="schematic-absorber-label">PML or Rayleigh absorbing layer</text>
  <text x="545" y="286" class="schematic-label">Radiated waves</text>
  <text x="850" y="165" transform="rotate(90 850 165)" class="schematic-fixed-label">Fixed exterior face</text>
</svg>
</div>

The schematic shows an absorbing-boundary case. The inner soil is followed by
one DRM element layer, then the PML or Rayleigh absorbing layer. Fixities are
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

<div class="femora-result-figure" markdown>
![Surface target and deconvolved DRM incident acceleration](../assets/examples/dynamic-pile-soil-interaction/drm-acceleration-history.png)
</div>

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

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js"></script>

Each boundary was run once for the full 12 s.

<femora-plot src="../../assets/examples/dynamic-pile-soil-interaction/boundaries.json" name="head_x" size="full" legend="only">Legend of the boundary plots.</femora-plot>
<femora-plot src="../../assets/examples/dynamic-pile-soil-interaction/boundaries.json" name="head_x" size="full" height="260" decimals="2" legend="none">Pile-head x displacement for the three boundaries.</femora-plot>
<div class="plot-row plot-cols-2">
<femora-plot src="../../assets/examples/dynamic-pile-soil-interaction/boundaries.json" name="ground_x" size="full" height="220" decimals="3" legend="none">Ground x displacement 4 m from the pile.</femora-plot>
<femora-plot src="../../assets/examples/dynamic-pile-soil-interaction/boundaries.json" name="ground_z" size="full" height="220" decimals="3" legend="none">Ground z displacement 4 m from the pile.</femora-plot>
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
