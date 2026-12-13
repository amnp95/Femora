---
title: Reinforced-Concrete Fiber Column
---

# Reinforced-concrete fiber column

In [Cyclic Loading of Steel](steel02.md), the whole bar stretched or shortened
together. Bend a column and the situation changes. One face shortens while
the opposite face can go into tension. How can a single beam element
represent both sides?

Build a 3 m cantilever with a 500 mm square section. Hold a compression
force of 1,000 kN at the top, then push and pull the column sideways.
At the end, measure how far the top remains from its starting position.

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js?v=2"></script>
<script type="module" src="../../javascripts/fiber-section.js"></script>

## Explore the section

Each small rectangle represents a concrete fiber. Each circle represents
a reinforcing bar. Select **Core**, **Cover**, or **Steel** to isolate the
material. Select it again to restore the full section.

<fiber-section src="../../assets/tutorials/rc-fiber-column/section.json">The 400 mm square core has 64 fibers. The 50 mm cover has 28 fibers. Two layers of four bars give a total steel area of 3,920 mm².</fiber-section>

A fiber has a position, an area and a uniaxial material. At each section,
the axial strain and curvature determine the strain in each fiber.
Multiplying its stress by its area gives its force. Summing the forces
and their moments gives the section response.

## Define the materials

Use metres and kilonewtons, so stresses are in kPa. Enter compressive
stresses and strains as negative values. The confined core reaches its
peak stress at a strain of −0.004. The cover reaches its peak earlier,
at −0.002, and loses strength more quickly.

Use `Steel01` for the bars. They yield at 420 MPa. After yielding,
`b=0.01` gives a tangent stiffness of 1% of the initial stiffness.

```python
--8<-- "examples/tutorials/rc_fiber_column.py:materials"
```

## Divide the section into fibers

The origin is at the center of the section. The local $y$ axis runs
horizontally across the diagram and $z$ runs upward. Each rectangular
patch takes a material, the number of subdivisions along each axis, and
two opposite corners.

Start with an 8 × 8 core. Extend the top and bottom cover strips across
the full width. Fit the side strips between them so the corners are
counted only once.

```python
--8<-- "examples/tutorials/rc_fiber_column.py:section"
```

Each layer includes its two endpoints. The eight bars contribute
$8 \times 490 = 3{,}920$ mm² of steel, or **1.57%** of the gross area.
This section adds the bars to the concrete patches without subtracting
the area they occupy.

## Build the cantilever

Place three one-metre elements along the global $Z$ axis. Each force-based
element evaluates the fiber section at five integration points along its
length. The `PDelta` transformation accounts for the additional moment
from the axial force as the column moves sideways.

Fix all six degrees of freedom at the base and select the top node for
both loads.

```python
--8<-- "examples/tutorials/rc_fiber_column.py:column"
```

## Reverse the lateral force

The axial force acts along negative $Z$. The lateral force acts along $X$.
First push to +50 kN, then pull to −50 kN. Repeat at ±110 kN and unload.

Each stage holds its final force. To move from +50 kN to −50 kN, the next
pattern must add **−100 kN**. Compute each change from consecutive targets.

```python
--8<-- "examples/tutorials/rc_fiber_column.py:loads"
```

## Record and run

Bring the column to equilibrium under compression before starting the
recorder. Apply each lateral ramp in 5 kN increments. Resetting the load
factor to zero starts the next ramp while preserving the previous loads
and the material history.

```python
--8<-- "examples/tutorials/rc_fiber_column.py:analysis"
```

## Results

Find the element nearest the base by its center elevation. Its first
force component is the global $X$ force at the lower end. Reverse the
sign to plot base shear in the direction of the applied force.

```python
--8<-- "examples/tutorials/rc_fiber_column.py:results"
```

<femora-plot src="../../assets/tutorials/rc-fiber-column/results.json" name="loop" series="Femora" decimals="2">Base shear versus top displacement during the two load cycles.</femora-plot>

Follow the curve to +110 kN. The top has moved **7.66 mm**. Follow the
unloading branch back to zero shear. The displacement is still **+0.35 mm**.
The different loading and unloading paths form a hysteresis loop.

<femora-plot src="../../assets/tutorials/rc-fiber-column/results.json" name="history" size="wide" height="230" decimals="2">Top displacement over 128 lateral load steps.</femora-plot>

The last reversal takes the column to −110 kN. When the lateral force
returns to zero at step 128, the top remains **0.17 mm** to the negative
side. The axial force is still acting.

<details class="example" id="comparison" markdown="1">
<summary>Run the same model with OpenSees</summary>

Replace `results = model.run()` and the remaining Python code with the export.

```python
model.export_to_tcl("column.tcl")
```

Run OpenSees with VTKHDF support in the same directory.

```bash
OpenSees column.tcl
```

<femora-plot src="../../assets/tutorials/rc-fiber-column/results.json" name="loop" decimals="2">Femora and OpenSees responses at all 128 load steps.</femora-plot>

The two curves nearly coincide. The largest difference in top displacement
is about 0.00009 mm. The two static solvers use different convergence
tests, which explains the small differences near equilibrium.

</details>

<script defer src="../../javascripts/comparison.js"></script>

??? example "View the complete Python script"
    ```python
    --8<-- "examples/tutorials/rc_fiber_column.py:materials"

    --8<-- "examples/tutorials/rc_fiber_column.py:section"

    --8<-- "examples/tutorials/rc_fiber_column.py:column"

    --8<-- "examples/tutorials/rc_fiber_column.py:loads"

    --8<-- "examples/tutorials/rc_fiber_column.py:analysis"

    --8<-- "examples/tutorials/rc_fiber_column.py:results"
    ```

**Try it yourself.** Change `targets` to `[0, 50, -50, 0]` and run the
column again. How much displacement remains when you omit the larger cycle?
