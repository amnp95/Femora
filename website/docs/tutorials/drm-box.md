---
title: Introducing Seismic Waves with DRM
---

# Introducing seismic waves with DRM

Can a small box of soil reproduce the motion of a much larger site?
Start with a known pulse at the ground surface. Send a wave into the box
through its sides and base, then measure the motion at the center of the
surface.

The soil is uniform and there are no foundations or structures to scatter
the wave. We expect the center to follow the **free field**, the motion
the soil would have without a structure.

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js?v=3"></script>

## Follow the wave

The **Domain Reduction Method (DRM)** uses a thin layer of elements to
apply the forces that an incoming wave would exert on the soil inside
the box. Rotate the mesh and hide the orange **DRM layer** to see the
interior. The dot marks the point where we check the motion.

<div class="femora-embed">
  <iframe src="../../assets/viewer/viewer.html?scene=../scenes/drm-box.js"
          title="DRM layer and recorded horizontal acceleration through the soil box"
          loading="lazy"></iframe>
</div>

Select **Wave at y = 0** and press **Play**. The wave travels upward
while the soil moves horizontally. Blue and red show acceleration in
opposite directions along $x$. Pause near **0.193 s** to see the
largest acceleration at the surface.

## Build the model

=== "1. Soil"

    Use metres, kilograms and seconds. The soil is elastic, with a
    Young’s modulus of 200 MPa and a density of 2,100 kg/m³.

    ```python
    --8<-- "examples/tutorials/drm_box.py:soil"
    ```

=== "2. Mesh"

    Divide the 10 × 4 × 8 m box into 0.5 m bricks. Put the origin
    at the center of the ground surface so we can find it again in
    the results.

    ```python
    --8<-- "examples/tutorials/drm_box.py:mesh"
    ```

=== "3. Constraints"

    Fix the outer nodes on the sides and base. Leave the interior
    surface nodes free to move. These fixed boundaries work for this
    uniform free-field check. A pile or a structure can scatter waves
    back toward the boundary and requires a different treatment.

    ```python
    --8<-- "examples/tutorials/drm_box.py:constraints"
    ```

=== "4. Surface pulse"

    The supplied Ricker pulse describes the motion we want at the
    surface. Applying it directly at the base would change the pulse
    as it travels through the soil.

    <femora-plot src="../../assets/tutorials/drm-box/results.json" name="pulse" decimals="2" size="wide" height="210">Target surface acceleration in g.</femora-plot>

    Use the shear-wave speed of the soil to describe the same 8 m layer
    in one dimension. `deconvolve` works backward from the surface
    record to find the incoming wave. Convert that wave from g to m/s²
    before writing the DRM file.

    ```python
    --8<-- "examples/tutorials/drm_box.py:motion"
    ```

    The two input files are in `examples/inputs/motions` in the Femora
    repository. For a separate installation, set `FEMORA_MOTIONS_DIR`
    to the folder containing those files.

=== "5. DRM loading"

    Use the assembled mesh to calculate the motion at the nodes of the
    outermost layer of bricks. The H5DRM file stores that motion.
    The load pattern converts it to forces during the analysis.
    The file and mesh share the same coordinates, so the transformation
    leaves the axes and origin unchanged.

    ```python
    --8<-- "examples/tutorials/drm_box.py:loading"
    ```

=== "6. Recorder"

    Save displacement and acceleration every 0.002 s throughout the
    box. The animation uses the nodes in the vertical plane at $y=0$.

    ```python
    --8<-- "examples/tutorials/drm_box.py:recorder"
    ```

=== "7. Analysis and run"

    Use an implicit analysis with the same 0.001 s time step as the
    incoming motion. Run for 0.4 s to capture the pulse.

    ```python
    --8<-- "examples/tutorials/drm_box.py:analysis"
    ```

## Results

Read the horizontal acceleration at the surface center. A 1 g pulse
should give a peak close to 9.81 m/s².

```python
--8<-- "examples/tutorials/drm_box.py:results"
```

Femora gives **9.84 m/s² at 0.193 s**. To check the whole motion, compare
the time histories with the free field at the same elevation and times.
The reference uses the surface displacement in the DRM file and its
centered second difference for acceleration.

=== "Acceleration"

    <femora-plot src="../../assets/tutorials/drm-box/results.json" name="acceleration" decimals="2" size="wide" height="265">Horizontal surface acceleration against the free field.</femora-plot>

    The largest difference is **0.39%** of the peak free-field acceleration.

=== "Displacement"

    <femora-plot src="../../assets/tutorials/drm-box/results.json" name="displacement" decimals="2" size="wide" height="265">Horizontal surface displacement against the free field.</femora-plot>

    The largest difference is **0.045%** of the peak free-field displacement.

<details class="example" id="comparison" markdown="1">
<summary>Compare with OpenSees</summary>

Replace `results = model.run()` and the remaining Python code with the export.

```python
model.export_to_tcl("box.tcl")
```

Keep `free_field.h5drm` in place. Run OpenSees with H5DRM and VTKHDF
support in the same directory.

```bash
OpenSees box.tcl
```

<femora-plot src="../../assets/tutorials/drm-box/results.json" name="compare_acceleration" decimals="2" size="wide" height="255">Femora and OpenSees surface acceleration.</femora-plot>

<femora-plot src="../../assets/tutorials/drm-box/results.json" name="compare_displacement" decimals="2" size="wide" height="255">Femora and OpenSees surface displacement.</femora-plot>

Both runs use the same implicit time step. The curves overlap. Relative
to the corresponding free-field peaks, the largest differences between
the solvers are $2.8\times10^{-10}$ for acceleration and
$2.0\times10^{-12}$ for displacement.

</details>

<script defer src="../../javascripts/comparison.js"></script>

??? example "View the complete Python script"
    ```python
    --8<-- "examples/tutorials/drm_box.py:soil"

    --8<-- "examples/tutorials/drm_box.py:mesh"

    --8<-- "examples/tutorials/drm_box.py:constraints"

    --8<-- "examples/tutorials/drm_box.py:motion"

    --8<-- "examples/tutorials/drm_box.py:loading"

    --8<-- "examples/tutorials/drm_box.py:recorder"

    --8<-- "examples/tutorials/drm_box.py:analysis"

    --8<-- "examples/tutorials/drm_box.py:results"
    ```

**Try it yourself.** Move the recording point to `(0, 0, -4)` and run
again. Does the first part of the wave arrive earlier at mid-depth?

Next, see how a [two-pile bent](../examples/two-pile-bent-drm.md)
responds to a wave traveling through the soil.
