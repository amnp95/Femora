---
title: Elastic Cantilever
icon: material/file-document-outline
---

# Elastic Cantilever: OpenSees and FemoraX

A 4 m cantilever of four displacement-based beam elements with an elastic
section carries a transverse tip load of 1 kN, applied in ten equal steps by a
static purpose stage. One Femora model is written for both solvers, and both
tip deflections are compared with the Euler-Bernoulli solution at every step.

<div class="tutorial-actions" markdown>
[:material-code-braces: View source](https://github.com/GeotechUW/Femora/blob/main/examples/verification/elastic_cantilever.py){ .tutorial-action .tutorial-action--source target="_blank" rel="noopener" }
</div>

| | |
|---|---|
| **Reference** | $\delta = P L^3 / (3 E I)$ |
| **Elements** | `dispBeamColumn`, elastic section, 2 Gauss points |
| **Process** | `model.analysis.static(steps=10)` |
| **OpenSees** | Newton, LoadControl 0.1 (the stage's default procedure) |
| **FemoraX** | Newton with its matrix-free Krylov solve, LoadControl 0.1 |

## Result

![Tip load against tip deflection](../assets/verification/elastic-cantilever.png)

| Solver | Tip deflection (m) | Largest difference from $P L^3 / (3 E I)$ over the ten steps |
|---|---|---|
| OpenSees | $-8.000000002 \times 10^{-4}$ | $2.2 \times 10^{-15}$ |
| FemoraX | $-8.000000002 \times 10^{-4}$ | $1.2 \times 10^{-15}$ |

A displacement-based beam interpolates its deflection with cubic polynomials,
which contain the exact deflection under end loads, so both solvers reproduce
the closed form to rounding.

## The model

```python
--8<-- "examples/verification/elastic_cantilever.py:model"
```

The process holds the load, a VTKHDF recorder and one static purpose stage.
Each solver applies the load in ten steps of 0.1; for OpenSees the stage writes
the default procedure documented on `StaticStage`.

```python
--8<-- "examples/verification/elastic_cantilever.py:process"
```

## Running both solvers

```python
--8<-- "examples/verification/elastic_cantilever.py:verify"
```

`export_both` writes `opensees/elastic_cantilever.tcl` and
`femorax/elastic_cantilever.femorax.h5`, and `run_both` runs the solvers named
by `FEMORA_OPENSEES` and `FEMORA_FEMORAX`.

!!! note "The elastic beam element"
    The cantilever uses `model.element.beam.disp` rather than
    `model.element.beam.elastic`: the OpenSees build used here (955ceb0) fails
    on `elasticBeamColumn` with a section, whose shear areas it leaves
    uninitialized. FemoraX writes `elasticBeamColumn` as a displacement-based
    beam with its elastic section.
