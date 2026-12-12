---
title: Cyclic Loading of Steel
---

# Cyclic loading of steel

Pull a steel bar in tension, push it into compression, then pull it again.
Will it return to its original length when you remove the load?

The bar is 1 m long and has a cross-sectional area of 100 mm². A force of
36 kN produces a stress of 360 MPa, just above the steel’s yield stress of
350 MPa. Follow the curve from the origin to the first peak, down to
−360 MPa and back up to the second peak.

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js"></script>

<femora-plot src="../../assets/tutorials/steel02/results.json" name="loop" size="standard">The strain at 360 MPa increases from 0.425% on first loading to 1.151% after compression. At zero force the bar retains 0.883% strain.</femora-plot>

The first time the stress reaches 360 MPa, the strain is **0.425%**.
The second time, it is **1.151%**. This dependence on loading history is
called hysteresis. The orange point marks the end of the last unloading
step. The bar is still **8.83 mm longer** than it was at the start.

## Define the steel

Use newtons and millimetres, so stress is in MPa. In Steel02, `E0` is the
initial elastic modulus and `b=0.02` sets the post-yield slope to 2% of
that modulus.

One fiber represents the entire cross section because the axial strain
is uniform. The three-dimensional section requires a torsional stiffness
`GJ`, which has no effect on this axial test.

```python
--8<-- "examples/tutorials/steel02.py:steel"
```

## Restrain the bar

Use a single truss element along the global $x$ axis. Fix the left end and
allow the right end to move only along the bar. This idealized test isolates
the material response and excludes buckling.

```python
--8<-- "examples/tutorials/steel02.py:mesh"
```

## Reverse the load

Each static stage holds its final force. To go from +36 kN to −36 kN,
add **−72 kN**. Resetting the load factor lets each new ramp start at
zero while the steel retains its loading history. Use 100 N increments
to resolve the changes in stiffness at each reversal.

```python
--8<-- "examples/tutorials/steel02.py:cycle"
```

## Read the stress and strain

Divide the extension by the original length to get strain. The recorder
reports the force at the fixed end first. Reverse its sign and divide by
the area so that tension is positive.

```python
--8<-- "examples/tutorials/steel02.py:response"
```

```text
Residual strain = 0.883%
```

??? example "Run the same model with OpenSees"
    Export the model from Python.

    ```python
    model.export_to_tcl("steel02.tcl")
    ```

    Run OpenSees with VTKHDF support in the same directory.

    ```bash
    OpenSees steel02.tcl
    ```

??? example "View the complete Python script"
    ```python
    --8<-- "examples/tutorials/steel02.py:steel"

    --8<-- "examples/tutorials/steel02.py:mesh"

    --8<-- "examples/tutorials/steel02.py:cycle"

    --8<-- "examples/tutorials/steel02.py:response"
    ```

**Try it yourself.** Reduce the peak forces to ±20 kN. How much strain
remains after unloading?
