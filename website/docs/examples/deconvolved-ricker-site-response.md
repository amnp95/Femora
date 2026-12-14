---
title: Deconvolved Ricker-Wave Site Response
icon: material/file-document-outline
---

# Deconvolved Ricker-Wave Site Response

What motion at the base of an 18 m soil column will produce a **1 g
Ricker pulse** at the surface? First work backward through the soil
profile to find the base acceleration. Then apply that motion to the
finite-element model and check what reaches the surface.

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js?v=3"></script>

## From the surface to the base

The base starts moving before the surface. Its largest acceleration is
**0.430 g**, about 0.08 s before the largest surface acceleration.
The two pulses also have different shapes because the soil amplifies
some frequencies more than others.

=== "Target and base motion"

    <femora-plot src="../../assets/examples/deconvolved-ricker-site-response/results.json" name="input" decimals="2" size="wide" height="255">Target surface pulse and calculated base acceleration.</femora-plot>

=== "Target spectrum"

    <femora-plot src="../../assets/examples/deconvolved-ricker-site-response/results.json" name="spectrum" decimals="2" size="wide" height="255">The target pulse has its largest Fourier amplitude at 10 Hz.</femora-plot>

The transfer function $H(f)$ describes how the soil changes the amplitude
and phase of each frequency. **Deconvolution** divides the target spectrum
by this transfer function to find the base motion.

$$
A_{\mathrm{base}}(f) = \frac{A_{\mathrm{surface}}(f)}{H(f)}
$$

## Soil profile

The [layered elastic column](layered-elastic-soil-column.md) has 10 m of
dense Ottawa sand at the base, 6 m of loose Ottawa sand in the middle and
2 m of dense Monterey sand at the surface. Here we use the same profile
with 25 standard brick elements.

<div class="femora-embed">
  <iframe src="../../assets/viewer/viewer.html?scene=../scenes/soil-column.js&amp;variant=elastic&amp;motion=ricker"
          title="Horizontal motion of the soil column during the Ricker pulse"
          style="height:490px" loading="lazy"></iframe>
</div>

Press **Play** to follow the pulse. The mesh shows horizontal displacement
relative to the base. Set **Deformation** to **0×** to see the original
column. The largest relative displacement is about 4.3 mm.

## Build the model

=== "1. Soil and damping"

    Use metres, kilonewtons, tonnes and seconds. Define the soil properties
    once for both calculations. Split the dense Ottawa sand into three
    mesh parts to vary the element height. Set Rayleigh damping to 3% at
    2.76 and 13.84 Hz.

    ```python
    --8<-- "examples/site_response/deconvolved_ricker_site_response.py:soil"
    ```

=== "2. Deconvolution"

    Read the target pulse from `examples/inputs/motions`. If you keep the
    two Ricker files elsewhere, set `FEMORA_MOTIONS_DIR` to their folder.

    The transfer function reads the layers from the surface down. Calculate
    $V_s=\sqrt{G/\rho}$ for each layer and convert the density to kg/m³
    for the transfer function. Keep the aligned target returned by
    `deconvolve` so both records use the same time origin.

    ```python
    --8<-- "examples/site_response/deconvolved_ricker_site_response.py:motion"
    ```

=== "3. Mesh and constraints"

    Build the 1 m × 1 m column from the base up. Tie the nodes at each
    elevation so each horizontal slice moves together. Fix the base.

    ```python
    --8<-- "examples/site_response/deconvolved_ricker_site_response.py:mesh"
    ```

=== "4. Loading"

    Apply the calculated base motion in the $x$ direction. The factor
    `g` converts the acceleration from units of g to m/s².

    ```python
    --8<-- "examples/site_response/deconvolved_ricker_site_response.py:loading"
    ```

=== "5. Recorder"

    Record acceleration, displacement and velocity every 0.001 s.

    ```python
    --8<-- "examples/site_response/deconvolved_ricker_site_response.py:recorder"
    ```

=== "6. Analysis and run"

    Establish gravity before applying the base motion. Run for 5 s to
    include the free vibration after the pulse.

    ```python
    --8<-- "examples/site_response/deconvolved_ricker_site_response.py:analysis"
    ```

## Results

Uniform excitation gives acceleration **relative to the base**. Divide
the recorded acceleration by 9.81 and add the base acceleration in g
to recover the absolute surface motion.

```python
--8<-- "examples/site_response/deconvolved_ricker_site_response.py:results"
```

=== "Surface acceleration"

    <femora-plot src="../../assets/examples/deconvolved-ricker-site-response/results.json" name="response" decimals="2" size="wide" height="265">Computed and target surface acceleration during the pulse.</femora-plot>

    The computed surface peak is **1.000 g**. The peaks agree closely,
    but the curves differ slightly on either side. Over the full aligned
    target record, the RMS difference is **3.93%** of the target RMS.

=== "Amplification"

    <femora-plot src="../../assets/examples/deconvolved-ricker-site-response/results.json" name="transfer" decimals="2" size="wide" height="265">Surface-to-base Fourier amplitude ratio and analytical transfer function.</femora-plot>

    Divide the surface Fourier amplitude by the base amplitude. Both
    curves peak at **3.53 Hz**, where the soil amplifies the base motion
    by a factor of **26.75**. The target pulse has its largest amplitude
    at 10 Hz.

    The 5 s record gives FFT samples 0.2 Hz apart. Zero-padding both
    records samples the same spectra every 0.01 Hz, revealing the peak
    between the original samples. The analytical curve uses the same grid.

<details class="example" id="comparison" markdown="1">
<summary>Compare with OpenSees</summary>

Replace `results = model.run()` and the remaining Python code with the export.

```python
model.export_to_tcl("ricker.tcl")
```

Run OpenSees with VTKHDF support in the same directory.

```bash
OpenSees ricker.tcl
```

<femora-plot src="../../assets/examples/deconvolved-ricker-site-response/results.json" name="comparison" decimals="2" size="wide" height="250">Absolute surface acceleration from Femora and OpenSees.</femora-plot>

The curves overlap. Over all 5,000 samples the largest difference
between the solvers is about $1.2\times10^{-10}$ g.

<femora-plot src="../../assets/examples/deconvolved-ricker-site-response/results.json" name="difference" decimals="2" size="wide" height="215">Difference between the two computed surface accelerations during the pulse.</femora-plot>

</details>

<script defer src="../../javascripts/comparison.js"></script>

??? example "Save the plots and movie"
    Set `WRITE_PLOTS` or `WRITE_MOVIE` to `True` to save the files in
    `results.output_dir`. The movie shows the same time window as the
    interactive viewer with horizontal motion magnified 150 times.

    ```python
    --8<-- "examples/site_response/deconvolved_ricker_site_response.py:plots"

    --8<-- "examples/site_response/deconvolved_ricker_site_response.py:movie"
    ```

??? example "View the complete Python script"
    ```python
    --8<-- "examples/site_response/deconvolved_ricker_site_response.py:soil"

    --8<-- "examples/site_response/deconvolved_ricker_site_response.py:motion"

    --8<-- "examples/site_response/deconvolved_ricker_site_response.py:mesh"

    --8<-- "examples/site_response/deconvolved_ricker_site_response.py:loading"

    --8<-- "examples/site_response/deconvolved_ricker_site_response.py:recorder"

    --8<-- "examples/site_response/deconvolved_ricker_site_response.py:analysis"

    --8<-- "examples/site_response/deconvolved_ricker_site_response.py:results"

    --8<-- "examples/site_response/deconvolved_ricker_site_response.py:plots"

    --8<-- "examples/site_response/deconvolved_ricker_site_response.py:movie"
    ```

**Try it yourself.** Change the damping ratio from `0.03` to `0.05`
and rerun both calculations. How does the required base pulse change?
