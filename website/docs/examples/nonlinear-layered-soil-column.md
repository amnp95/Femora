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

=== "1. Surface acceleration"

    Uniform excitation gives acceleration relative to the base. The peak magnitude is **9.224 m/s²** in this run. The plot keeps the high and low values in short windows. The peak comes from the full history.

    ```python
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:surface"
    ```

    <femora-plot src="../../assets/examples/nonlinear-layered-soil-column/results.json" name="surface" size="full" height="240">Relative horizontal acceleration at the surface during the 20 s sweep.</femora-plot>

=== "2. Stress–strain loops"

    Choose the element centered 5.25 m below the surface in loose Ottawa sand. Pair the shear stress and strain at each recorded time, keeping the samples in time order.

    ```python
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:loop"
    ```

    <femora-plot src="../../assets/examples/nonlinear-layered-soil-column/results.json" name="loop" size="standard">Shear stress versus shear strain in loose Ottawa sand at 5.25 m depth.</femora-plot>

    The peak shear strain magnitude reaches **0.4963%**. The unloading
    path separates from the loading path. The area enclosed by a closed
    loop gives the energy dissipated per unit volume during that cycle.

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
<summary>Compare Femora and OpenSees</summary>

The published TACC runs compare relative surface acceleration and the two
components of the shear loop at 5.25 m. Each entry is the largest absolute
difference on a common 0.002 s grid divided by the peak magnitude of the
corresponding OpenSees history.

| Comparison, OpenSees against FemoraX | Surface acceleration | Loose sand $\tau_{zx}$ | Loose sand $\gamma_{zx}$ |
|---|---|---|---|
| Same procedure | $6.3 \times 10^{-4}$ | $2.8 \times 10^{-4}$ | $9.4 \times 10^{-5}$ |
| Implicit purpose stage | $2.3 \times 10^{-3}$ | $8.2 \times 10^{-4}$ | $1.5 \times 10^{-4}$ |
| Own defaults | $1.5 \times 10^{-2}$ | $5.7 \times 10^{-3}$ | $1.5 \times 10^{-3}$ |

**Same procedure.** Both solvers use Newmark ($\gamma=1/2$, $\beta=1/4$),
Newton iterations and an energy increment tolerance of $10^{-8}$ at
0.001 s steps. The automated check allows $2 \times 10^{-3}$ for each response.

![Surface acceleration with the same procedure](../assets/verification/nonlinear-soil-column-acceleration-same-procedure.png)

![Stress-strain loops of the loose sand with the same procedure](../assets/verification/nonlinear-soil-column-loop-same-procedure.png)

**Implicit purpose stage.** With `scheme="implicit", dt=0.001`, the solvers
use different convergence tests. OpenSees checks the energy increment.
FemoraX checks the unbalanced force and subdivided 7 of 20,000 steps in
the published run.

**Own defaults.** This is the procedure used in the example. OpenSees uses
implicit integration at 0.001 s. Femora uses explicit integration with a
stable step that shortened from 0.00070 s to 0.00058 s as confinement increased.

![Surface acceleration with each program's default](../assets/verification/nonlinear-soil-column-acceleration-own-defaults.png)

Before yielding at about 2 s, the published runs agreed within $10^{-14}$
in acceleration and within $2 \times 10^{-9}$ in gravity stresses.
After yielding, the response is sensitive to when Newton iterations stop.
Changing the FemoraX energy tolerance from $10^{-8}$ to $10^{-10}$
changed the acceleration by $1.3 \times 10^{-3}$ of the peak, more than
the difference between solvers using the same procedure.

[View the comparison script](../assets/verification/nonlinear_layered_soil_column.py.txt).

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
    --8<-- "examples/site_response/nonlinear_layered_soil_column.py:loop"
    ```
