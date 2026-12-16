---
title: Nonlinear Layered Soil Column
icon: material/file-document-outline
---

# Nonlinear Layered Soil Column

How does loose sand respond when the direction of shaking reverses?
Run the first 20 seconds of the [elastic column’s frequency sweep](layered-elastic-soil-column.md#input-motion)
and follow one element through repeated cycles of loading and unloading.

## Soil profile

<div class="femora-embed">
  <iframe
    src="../../assets/viewer/viewer.html?scene=../scenes/soil-column.js&amp;variant=nonlinear&amp;fallback=../examples/soil-column/profile.svg"
    aria-label="Interactive nonlinear layered soil-column mesh"
    loading="lazy"
  ></iframe>
</div>

Select a legend entry to highlight it in the column. Select it again to clear.

The 18 m column has the same 25 elements and laminar boundaries as the
[elastic column](layered-elastic-soil-column.md#soil-profile). Here each sand
uses `PressureDependMultiYield`. Its stiffness depends on confinement, and
shearing can leave permanent strain. The table gives the reference shear
modulus at 80 kPa.

| Stratum | Thickness (m) | $G_{ref}$ (MPa) | Unit weight (kN/m$^3$) | Friction angle |
|---|---:|---:|---:|---:|
| Dense Ottawa | 10.0 | 145 | 19.9 | 40 degrees |
| Loose Ottawa | 6.0 | 75 | 19.1 | 29 degrees |
| Dense Monterey | 2.0 | 42 | 19.8 | 40 degrees |

## Build the model

Run the tabs in order in one Python session, or run the example from the
Femora repository root.

```bash
python examples/site_response/nonlinear_layered_soil_column.py
```

=== "1. Profile"

    The three dense Ottawa mesh parts share one material. Enter the layers from the base up.

    ```python
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:configuration"
    ```

=== "2. Materials and mesh"

    Convert the reference moduli from Pa to kPa for a consistent kN, m, s system. Each `SSPbrick` carries its own weight. Use 3% Rayleigh damping at 2.76 and 13.84 Hz.

    ```python
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:materials"
    ```

=== "3. Boundaries"

    Merge the interfaces, tie the nodes at each elevation to move together and fix the base.

    ```python
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:assembly-and-constraints"
    ```

=== "4. Loading"

    Apply the sweep in the x direction. The input is in units of gravity, so multiply it by 9.81 to obtain m/s².

    ```python
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:loading"
    ```

=== "5. Recorders"

    Record nodal acceleration and the six stress and strain components of each element. The requested interval is 0.002 s.

    ```python
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:record"
    ```

=== "6. Steps and analysis"

    The gravity stage first balances the column with elastic materials. It then activates plasticity and restores equilibrium before shaking starts. Start the recorder after gravity to capture only the dynamic response.

    ```python
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:steps"
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:run"
    ```

## Results

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js"></script>

=== "1. Surface acceleration"

    Uniform excitation gives acceleration relative to the base. The peak magnitude is **9.224 m/s²**.

    ```python
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:surface"
    ```

    <femora-plot src="../../assets/examples/nonlinear-layered-soil-column/results.json" name="surface" decimals="2" size="full" height="240">Relative horizontal acceleration at the surface during the 20 s sweep.</femora-plot>

=== "2. Amplification"

    The recorder gives acceleration relative to the base. Add the base
    motion to get absolute surface acceleration. Then divide its Fourier
    amplitude by the base amplitude at each frequency.

    <femora-plot src="../../assets/examples/nonlinear-layered-soil-column/results.json" name="amplification" size="standard" decimals="2">Surface-to-base amplitude ratio from 0.5 to 11 Hz.</femora-plot>

    The largest ratio in the plotted band is **3.17 at 9.95 Hz**.
    The sand changes stiffness as it yields, so the ratio describes this
    particular sweep. A stronger input can change both the peak and its
    frequency.

    ??? example "Calculate the amplitude ratio"
        The explicit time step can change during shaking. Interpolate both
        histories onto a uniform time grid before taking the Fourier transforms.

        ```python
        --8<-- "examples/site_response/nonlinear_layered_soil_column.py:amplification"
        ```

=== "3. Stress–strain loops"

    Choose the element centered 5.25 m below the surface in loose Ottawa sand. Pair the shear stress and strain at each recorded time, keeping the samples in time order.

    ```python
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:loop"
    ```

    <femora-plot src="../../assets/examples/nonlinear-layered-soil-column/results.json" name="loop" decimals="2" size="standard">Shear stress versus shear strain in loose Ottawa sand at 5.25 m depth.</femora-plot>

    The peak shear strain magnitude reaches **0.4963%**. The unloading
    path separates from the loading path. The area enclosed by a closed
    loop gives the energy dissipated per unit volume during that cycle.

<details class="example" id="comparison" markdown="1">
<summary>Run with OpenSees and compare results</summary>

Keep the mesh, materials and process steps. Replace `results = model.run()`
and the results code with the Tcl export.

```python
model.export_to_tcl("column.tcl")
```

Run OpenSees with VTKHDF support from the folder containing the Tcl file.

```bash
OpenSees column.tcl
```

Femora uses explicit time integration. The exported Tcl uses Newmark
integration with a 0.001 s step. Both analyses switch the sand to its
plastic response during gravity.

=== "Surface acceleration"

    Compare the reversals between 6 and 7 s. The curves nearly overlap
    even though the solvers take different time steps.

    <femora-plot src="../../assets/examples/nonlinear-layered-soil-column/comparison.json" name="motion" size="wide" height="255" decimals="2">Relative surface acceleration between 6 and 7 seconds.</femora-plot>

=== "Amplification"

    Both curves use the full 20 s record and the same input motion.

    <femora-plot src="../../assets/examples/nonlinear-layered-soil-column/comparison.json" name="spectra" size="standard" decimals="2">Surface-to-base amplitude ratios from Femora and OpenSees.</femora-plot>

=== "Stress–strain loops"

    Follow the loose sand at 5.25 m depth over the same second of shaking.

    <femora-plot src="../../assets/examples/nonlinear-layered-soil-column/comparison.json" name="loops" size="standard" decimals="2">Shear stress and strain between 6 and 7 seconds.</femora-plot>

</details>

<script defer src="../../javascripts/comparison.js"></script>

??? example "View the complete Python script"
    ```python
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:configuration"
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:materials"
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:assembly-and-constraints"
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:loading"
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:record"
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:steps"
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:run"
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:surface"
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:amplification"
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:loop"
    ```


**Try it yourself.** Set `motion_factor = 0.5 * GRAVITY` in step 4 and run
the model again. How does halving the input change the width of the shear loops?
