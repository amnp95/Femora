---
title: Layered Elastic Soil Column
icon: material/file-document-outline
---

# Layered Elastic Soil Column

Which frequencies does an 18 m soil deposit amplify most? Apply a horizontal
frequency sweep at the base and compare the acceleration at the ground
surface with the motion entering the column.

## Soil profile

<div class="femora-embed">
  <iframe
    src="../../assets/examples/layered-elastic-soil-column/index.html"
    title="Interactive layered elastic soil-column mesh"
    loading="lazy"
  ></iframe>
</div>

Three soils make up the column. The bottom 10 m of dense Ottawa sand is
divided into three mesh parts to vary the element height. Above it sit
6 m of loose Ottawa sand and 2 m of dense Monterey sand.

| Layer | Thickness (m) | $G$ (MPa) | Unit weight (kN/m$^3$) | $V_s$ (m/s) | Element height (m) |
|---|---:|---:|---:|---:|---:|
| Dense Ottawa, lower | 2.6 | 145 | 19.9 | 267.36 | 1.3 |
| Dense Ottawa, middle | 2.4 | 145 | 19.9 | 267.36 | 1.2 |
| Dense Ottawa, upper | 5.0 | 145 | 19.9 | 267.36 | 1.0 |
| Loose Ottawa | 6.0 | 75 | 19.1 | 196.27 | 0.5 |
| Dense Monterey | 2.0 | 42 | 19.8 | 144.25 | 0.5 |

The cross section is 1 m × 1 m. Each row of the table defines one mesh part,
listed from the fixed base up to the free surface. The resulting mesh has
25 `SSPbrick` elements and 104 nodes.

## Build the column

Run the example from the Femora checkout so the two sweep files in
`examples/inputs/motions` are available.

```bash
python examples/site_response/layered_elastic_soil_column.py
```

Use kN, m and s. Divide unit weight by gravitational acceleration to get
mass density. The Rayleigh damping ratio is 3% at 2.76 Hz and 13.84 Hz.

```python
--8<-- "examples/site_response/layered_elastic_soil_column.py:configuration"
```

For each layer, convert $G$ from Pa to kPa and compute $E=2G(1+\nu)$.
The negative body force applies the soil’s weight in the vertical direction.

```python
--8<-- "examples/site_response/layered_elastic_soil_column.py:layered-mesh"
```

Merge coincident nodes between layers. Tie the nodes at each elevation
so that each horizontal slice moves as a unit. These laminar constraints
let the narrow three-dimensional mesh represent one-dimensional wave
propagation. Restrain all three translations at the base.

```python
--8<-- "examples/site_response/layered_elastic_soil_column.py:assembly-and-constraints"
```

## Apply gravity and shake the base

The gravity stage brings the soil to rest before shaking starts. The input
record gives acceleration in units of $g$. Multiply by 9.81 to obtain m/s²
and apply the motion along the global $x$ axis.

??? example "View the input sweep"
    ![Horizontal base acceleration during the frequency sweep](../assets/examples/layered-elastic-soil-column/frequency-sweep.png){ loading=lazy }

```python
--8<-- "examples/site_response/layered_elastic_soil_column.py:gravity"
```

The `column` recorder requests acceleration every 0.002 s. A second
recorder, `site_response`, requests displacement, velocity and acceleration
every 0.01 s for visualizing the deformation. Run both in the same
50 s dynamic analysis.

```python
--8<-- "examples/site_response/layered_elastic_soil_column.py:run"
```

## Read the surface motion

Open `results["column"]` to read the horizontal acceleration at one
surface node. Uniform excitation gives motion relative to the base.
Add the base acceleration at each recorded time to recover absolute motion.

```python
--8<-- "examples/site_response/layered_elastic_soil_column.py:surface"
```

## Identify the resonant frequencies

=== "Amplification"

    The strongest peak occurs at **3.52 Hz**. At that frequency the surface
    Fourier amplitude of acceleration is **26.6 times** the base amplitude.
    The smaller peaks show higher modes of the column.

    <femora-plot src="../../assets/examples/layered-elastic-soil-column/results.json" name="transfer" size="standard">Amplification peaks near 3.52, 9.06, 15.58 and 20.86 Hz.</femora-plot>

=== "Deformed response"

    The animation exaggerates horizontal displacement. Each color marks
    one physical stratum. The displacement field is available through
    `results["site_response"].open()`.

    <div class="femora-video">
      <video controls preload="none">
        <source src="../../assets/examples/layered-elastic-soil-column/response.mp4" type="video/mp4">
        Your browser does not support embedded MP4 video.
      </video>
    </div>

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js"></script>

FemoraX records at solver steps, so the actual sample times can differ
from the requested interval. Interpolate onto a uniform grid before
taking the Fourier transform. Exclude frequencies where the input amplitude
is below 0.1% of its maximum to avoid dividing by a nearly zero value.

```python
--8<-- "examples/site_response/layered_elastic_soil_column.py:transfer"
```

See the [analytical and OpenSees comparisons](../verification/layered-elastic-soil-column.md)
for all four peaks and the effect of the integration scheme.

??? example "Post-process a saved run"
    Use `results.manifest` to locate the saved run. Pass that file to the
    companion script to draw the analytical comparison without rerunning
    the model. Omit `--plot-only` to also generate the deformation movie.

    ```bash
    python examples/site_response/layered_elastic_soil_column_postprocess.py path/to/results.json --plot-only
    ```

??? example "View the original analytical comparison"
    ![Original numerical and analytical transfer functions](../assets/examples/layered-elastic-soil-column/transfer-function-comparison.png){ loading=lazy }

??? example "Run the same model with OpenSees"
    Export the model from Python.

    ```python
    model.export_to_tcl("column.tcl")
    ```

    In the same directory, run OpenSees with VTKHDF support.

    ```bash
    OpenSees column.tcl
    ```

??? example "View the complete Python script"
    ```python
    --8<-- "examples/site_response/layered_elastic_soil_column.py:configuration"

    --8<-- "examples/site_response/layered_elastic_soil_column.py:layered-mesh"

    --8<-- "examples/site_response/layered_elastic_soil_column.py:assembly-and-constraints"

    --8<-- "examples/site_response/layered_elastic_soil_column.py:gravity"

    --8<-- "examples/site_response/layered_elastic_soil_column.py:run"

    --8<-- "examples/site_response/layered_elastic_soil_column.py:surface"

    --8<-- "examples/site_response/layered_elastic_soil_column.py:transfer"
    ```
