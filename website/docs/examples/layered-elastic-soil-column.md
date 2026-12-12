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
    src="../../assets/viewer/viewer.html?scene=../scenes/soil-column.js&amp;variant=elastic&amp;fallback=../examples/soil-column/profile.svg"
    aria-label="Interactive layered elastic soil-column mesh"
    loading="lazy"
  ></iframe>
</div>

Select a legend entry to highlight it in the column. Select it again to clear.
[View the static soil profile](../assets/examples/soil-column/profile.svg).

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

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js"></script>

## Input motion

The base shakes horizontally for 50 s. The sweep starts slowly and
increases in frequency, exciting several modes of the soil column in one run.

??? example "Explore the input sweep"
    === "Applied motion"

        <femora-plot src="../../assets/examples/layered-elastic-soil-column/sweep.json" name="sweep" size="full" height="190">Horizontal base acceleration over the 50 s analysis.</femora-plot>

    === "3 to 12 seconds"

        <femora-plot src="../../assets/examples/layered-elastic-soil-column/sweep.json" name="detail" size="full" height="190">The cycles get shorter as the frequency increases.</femora-plot>

    The plot keeps the minimum and maximum in each short time window.
    The solver uses the full input record.

## Build the model

Run the tabs in order in one Python session, or run the complete example
from the Femora repository root.

```bash
python examples/site_response/layered_elastic_soil_column.py
```

=== "1. Profile"

    Use kN, m and s. Enter the layers from the base up. The final two
    values in each row give the layer thickness and the element height.

    ```python
    --8<-- "examples/site_response/layered_elastic_soil_column.py:configuration"
    ```

=== "2. Mesh"

    Start at $z=-18$ m. Each layer starts at the top of the previous
    one. Divide unit weight by gravity to obtain density and convert
    $E=2G(1+\nu)$ from Pa to kPa. The negative body force acts downward.

    All layers share a Rayleigh damping ratio of 3% at 2.76 Hz and 13.84 Hz.

    ```python
    --8<-- "examples/site_response/layered_elastic_soil_column.py:layered-mesh"
    ```

=== "3. Boundaries"

    Merge coincident nodes at layer interfaces. Tie the nodes at each
    elevation so each horizontal slice moves as a unit. Fix the three
    translations at the base. The column can now carry shear waves vertically.

    ```python
    --8<-- "examples/site_response/layered_elastic_soil_column.py:assembly-and-constraints"
    ```

=== "4. Loading"

    Define the base motion along the global $x$ axis. Multiply the input
    in units of $g$ by 9.81 to obtain m/s².

    ```python
    --8<-- "examples/site_response/layered_elastic_soil_column.py:loading"
    ```

=== "5. Recorders"

    Record acceleration every 0.002 s for the frequency analysis.
    Save the displacement, velocity and acceleration fields less often
    (every 0.01 s) to visualize the deformation.

    ```python
    --8<-- "examples/site_response/layered_elastic_soil_column.py:record"
    ```

=== "6. Steps and analysis"

    First let the column settle under gravity. Then activate the base
    motion and both recorders before shaking the column for 50 seconds.
    `model.run()` executes the steps in the order you added them.

    ```python
    --8<-- "examples/site_response/layered_elastic_soil_column.py:steps"
    --8<-- "examples/site_response/layered_elastic_soil_column.py:run"
    ```

## Results

=== "1. Surface acceleration"

    Open the `column` recorder and read one surface node. Uniform
    excitation gives acceleration relative to the base. Add the base
    acceleration at each recorded time to recover absolute motion.

    ```python
    --8<-- "examples/site_response/layered_elastic_soil_column.py:surface"
    ```

=== "2. Amplification"

    Use the surface history from the first tab. Interpolate onto a
    uniform time grid because Femora records at solver steps. Divide
    the surface Fourier amplitude by the base amplitude at each frequency,
    skipping frequencies where the input is below 0.1% of its maximum.

    ```python
    --8<-- "examples/site_response/layered_elastic_soil_column.py:transfer"
    ```

=== "3. Create a video"

    Set `WRITE_VIDEO` to `True` to save `response.mp4` in the run directory.
    The renderer reads the displacement field one frame at a time, exaggerates
    motion by a factor of 15 and colors the three soil strata by depth.

    ```python
    --8<-- "examples/site_response/layered_elastic_soil_column.py:video"
    ```

    To make a quick preview, increase `stride` from 2 to 20. This samples
    fewer recorded frames without changing the analysis.

## Response of the column

=== "Amplification"

    Femora predicts a maximum amplification of **26.6 at 3.52 Hz**.
    The analytical solution gives **26.2 at 3.55 Hz**. The smaller peaks
    show higher modes of the column.

    <femora-plot src="../../assets/examples/layered-elastic-soil-column/results.json" name="transfer" series="Femora, Analytical" size="standard">Femora peaks at 3.52 Hz and the analytical solution at 3.55 Hz.</femora-plot>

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

??? example "Run the same model with OpenSees"
    Export the model from Python.

    ```python
    model.export_to_tcl("column.tcl")
    ```

    In the same directory, run OpenSees with VTKHDF support.

    ```bash
    OpenSees column.tcl
    ```

<details class="example" id="comparison" markdown="1">
<summary>Compare Femora, OpenSees and the analytical solution</summary>

Both solvers predict the strongest amplification at **3.52 Hz**, close to
the analytical value of **3.55 Hz**. Their acceleration histories agree
most closely when they use the same integration scheme and time step.

<femora-plot src="../../assets/examples/layered-elastic-soil-column/results.json" name="transfer" size="wide">Femora and OpenSees peak at 3.52 Hz. The analytical peak is at 3.55 Hz.</femora-plot>

The two curves are the same as in the amplification plot. The four markers
show the published OpenSees peaks.

**Matched time integration**

Both solvers use Newton iterations and Newmark average acceleration
($\gamma=1/2$, $\beta=1/4$) with a 0.001 s step. The largest difference
in relative surface acceleration was **$2 \times 10^{-10}$ of the OpenSees
peak**. The automated check allows $10^{-6}$ of that peak.

```python
model.analysis.dynamic(final_time=50.0, scheme="implicit", dt=0.001)
```

**Default time integration**

With `model.analysis.dynamic(final_time=50.0)`, OpenSees uses the implicit
scheme at the record’s 0.001 s interval. Femora uses explicit central
differences at 0.9 of the stable step, about 0.00075 s. The largest
difference in relative surface acceleration rose to **2.2% of the peak**
($2.2 \times 10^{-2}$). The shift is clearest at the fourth resonance.

**Resonance peaks**

Each entry gives the frequency and the surface-to-base amplification.
The analytical model combines the three dense Ottawa mesh layers into
one stratum and assumes a stiff rock base. All four numerical peak
frequencies are within 1.4% of the analytical values.

| Peak | Analytical | OpenSees | Femora, same procedure | Femora, explicit |
|---|---|---|---|---|
| 1 | 3.55 Hz, 26.2 | 3.52 Hz, 26.6 | 3.52 Hz, 26.6 | 3.52 Hz, 26.6 |
| 2 | 9.10 Hz, 12.0 | 9.06 Hz, 12.0 | 9.06 Hz, 12.0 | 9.06 Hz, 11.9 |
| 3 | 15.65 Hz, 5.41 | 15.58 Hz, 5.38 | 15.58 Hz, 5.38 | 15.58 Hz, 5.38 |
| 4 | 21.00 Hz, 3.20 | 20.72 Hz, 3.13 | 20.72 Hz, 3.13 | 20.86 Hz, 3.15 |

**Reproduce the comparison**

Set `FEMORA_OPENSEES` and `FEMORA_FEMORAX` to the two executables. From
the repository root, run the following command.

```bash
python examples/verification/layered_elastic_soil_column.py
```

The [comparison script](../assets/verification/layered_elastic_soil_column.py.txt)
interpolates relative surface acceleration onto a common
0.002 s grid before comparing histories. It adds the base motion for
the transfer function. Only the matched procedure has a pass/fail tolerance.

??? note "Mesh count in the original report"
    The original summary lists 18 elements. The five layer subdivisions
    give 2 + 2 + 5 + 12 + 4 = 25 `SSPbrick` elements in the current script.
    The published curves and peak values above are unchanged.

</details>

<script defer src="../../javascripts/comparison.js"></script>

??? example "View the complete Python script"
    ```python
    --8<-- "examples/site_response/layered_elastic_soil_column.py:configuration"

    --8<-- "examples/site_response/layered_elastic_soil_column.py:layered-mesh"

    --8<-- "examples/site_response/layered_elastic_soil_column.py:assembly-and-constraints"

    --8<-- "examples/site_response/layered_elastic_soil_column.py:loading"

    --8<-- "examples/site_response/layered_elastic_soil_column.py:record"

    --8<-- "examples/site_response/layered_elastic_soil_column.py:steps"
    --8<-- "examples/site_response/layered_elastic_soil_column.py:run"

    --8<-- "examples/site_response/layered_elastic_soil_column.py:surface"

    --8<-- "examples/site_response/layered_elastic_soil_column.py:transfer"

    --8<-- "examples/site_response/layered_elastic_soil_column.py:video"
    ```
