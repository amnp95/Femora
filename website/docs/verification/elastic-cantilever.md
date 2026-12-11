---
title: Elastic Cantilever
icon: material/file-document-outline
---

# Elastic Cantilever

Build a 4 m cantilever, apply a 1 kN downward load at its free end, and
check the tip displacement against the Euler-Bernoulli solution. You can
run the same Femora model with OpenSees, FemoraX, or both.

<div class="tutorial-actions" markdown>
[:material-code-braces: View source](#full-script){ .tutorial-action .tutorial-action--source }
</div>

## What You Will Build

<div class="femora-embed femora-embed--cantilever">
  <iframe
    src="../../assets/tutorials/elastic-cantilever/index.html"
    title="Interactive four-element elastic cantilever model"
    loading="lazy"
  ></iframe>
</div>

The dashed line shows the four beam elements before loading. The solid
curve exaggerates their deflection. The left end is fixed. At the right end,
the tip moves in the negative global Z direction.

| | |
|---|---|
| **Reference** | $\delta = P L^3 / (3 E I)$ |
| **Elements** | `dispBeamColumn`, elastic section, 2 Gauss points |
| **Process** | `model.analysis.static(steps=10)` |
| **OpenSees** | Newton, LoadControl 0.1 (the stage's default procedure) |
| **FemoraX** | Newton with its matrix-free Krylov solve, LoadControl 0.1 |

## Run The Example

From the Femora repository, set the path to each solver you want to run.
You can omit either export command below.

```bash
export FEMORA_OPENSEES=/path/to/OpenSees
export FEMORA_FEMORAX=/path/to/femorax
python examples/verification/elastic_cantilever.py
```

Look in `example_outputs/verification/elastic_cantilever/` under your current
directory. Each solver has its own input file, log and `results/` folder.
The script saves the comparison as `elastic_cantilever.png`.

If you leave a solver unset, the script can still plot its previous results.
Run both solvers again after changing the model, or use a fresh working directory.

## Walk Through The Model

### 1. Define The Properties

Use metres, newtons and pascals throughout. The negative sign on
`TIP_LOAD` sets the direction of the force. The same section properties
will also appear in the analytical check.

```python
--8<-- "examples/verification/elastic_cantilever.py:configuration"
```

### 2. Create The Beam

The elastic section defines the bending stiffness about each local axis.
The member runs along global X, and the transformation places global Z
in its local XZ plane. Each displacement-based element integrates the
section response at two Gauss points.

```python
--8<-- "examples/verification/elastic_cantilever.py:model"
```

!!! note "Choosing the beam element"
    The OpenSees build used for these results (`955ceb0`) leaves the shear
    areas uninitialized when `elasticBeamColumn` takes a section. Using
    `model.element.beam.disp` gives both solvers the same formulation.

### 3. Mesh And Assemble The Member

Divide the line into four equal elements. After assembly the elements
share their end points, giving five nodes. Select the support and the
tip on this assembled mesh.

```python
--8<-- "examples/verification/elastic_cantilever.py:mesh"
```

### 4. Fix The Support And Apply The Load

At the left end, restrain all three translations and all three rotations.
The third entry in the load vector applies the force along global Z at
the tip. The linear time series scales that force as the analysis advances.

```python
--8<-- "examples/verification/elastic_cantilever.py:load"
```

### 5. Record The Response And Define The Process

Add the load pattern and start the recorder before the static stage.
The stage applies the load in ten equal increments. Halfway through the
stage, the beam carries half the final load.

```python
--8<-- "examples/verification/elastic_cantilever.py:process"
```

## Export And Run The Model

Both exports use the same assembled mesh and process. Each solver runs
in its own folder, so the relative recorder path `results` keeps their
outputs separate.

```python
--8<-- "examples/verification/elastic_cantilever.py:export"
```

OpenSees reads the Tcl file directly. The FemoraX command takes `run`
followed by the HDF5 model file. The script captures each solver's
output in `run.log`.

```python
--8<-- "examples/verification/elastic_cantilever.py:run"
```

## Verify The Tip Displacement

For a cantilever with an end load, the tip displacement is
$\delta = P L^3 / (3 E I)$. Here $P$ is the signed load, $L$ is the beam
length, $E$ is the elastic modulus and $I$ is the second moment of area.

The recorder's time values are the load factors for this static analysis.
Multiply the full-load solution by each factor to get the expected
displacement at that step. The script divides the largest absolute
difference by the magnitude of the full-load displacement.

```python
--8<-- "examples/verification/elastic_cantilever.py:verify"
```

## Results

![Tip load against tip deflection](../assets/verification/elastic-cantilever.png)

| Solver | Tip deflection (m) | Largest difference from $P L^3 / (3 E I)$ over the ten steps |
|---|---|---|
| OpenSees | $-8.000000002 \times 10^{-4}$ | $2.2 \times 10^{-15}$ |
| FemoraX | $-8.000000002 \times 10^{-4}$ | $1.2 \times 10^{-15}$ |

The graph shows downward load and deflection as positive magnitudes.
The recorded displacement is negative because the load acts downward.
Both solvers reproduce the analytical curve to rounding precision. The
cubic displacement field of the beam can represent the deflected shape
under a point load at the free end exactly.

## Try A Controlled Change

Double the beam length while keeping the section and load fixed. Before
running the script again, use the cubic dependence on length to predict
how much the tip displacement will increase.


## Full Script

The example imports the plotting helper from `backends.py` in the same
directory. You can run the file directly from the Femora checkout.

??? example "Show the complete Python script"
    ```python
    --8<-- "examples/verification/elastic_cantilever.py"
    ```
