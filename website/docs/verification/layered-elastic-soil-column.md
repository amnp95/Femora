---
title: Layered Elastic Soil Column
icon: material/file-document-outline
---

# Layered Elastic Soil Column: OpenSees and FemoraX

Femora's [layered elastic soil column](../examples/layered-elastic-soil-column.md)
(18 m, five layers, 3 % Rayleigh damping between 2.76 and 13.84 Hz) is built
with purpose stages, a gravity stage and a dynamic stage under the base
frequency sweep, and run by both solvers twice: with the same procedure, and
with each solver's own default. The surface-to-base transfer functions are
compared with the analytical solution of the layered profile.

<div class="tutorial-actions" markdown>
[:material-code-braces: View source](https://github.com/GeotechUW/Femora/blob/main/examples/verification/layered_elastic_soil_column.py){ .tutorial-action .tutorial-action--source target="_blank" rel="noopener" }
</div>

| | |
|---|---|
| **Reference** | Analytical transfer function of the layered profile (`femora.tools.transferFunction`) |
| **Elements** | `SSPbrick`, a 1 m $\times$ 1 m laminar column, 18 elements |
| **Process** | `gravity()`, the sweep (`uniform_excitation`), `dynamic(final_time=50.0, ...)` |
| **Same procedure** | `dynamic(..., scheme="implicit", dt=0.001)`: Newmark (1/2, 1/4) with Newton in both |
| **Own defaults** | `dynamic(final_time=50.0)`: OpenSees implicit at the record's 0.001 s, FemoraX explicit at 0.9 of its stable step (0.00075 s) |

## Results

![Transfer functions with the same procedure](../assets/verification/layered-elastic-soil-column-same-procedure.png)

With the same procedure the two solvers' surface accelerations agree within
$2 \times 10^{-10}$ of the peak, the tolerance of their Newton iterations.

![Transfer functions with each solver's default](../assets/verification/layered-elastic-soil-column-own-defaults.png)

With their own defaults they differ by $2.2 \times 10^{-2}$ of the peak: the
explicit central-difference scheme and the implicit average-acceleration scheme
discretize time differently, and the difference shows mostly in the highest
mode.

| Peak | Analytical | OpenSees | FemoraX, same procedure | FemoraX, explicit |
|---|---|---|---|---|
| 1 | 3.55 Hz, 26.2 | 3.52 Hz, 26.6 | 3.52 Hz, 26.6 | 3.52 Hz, 26.6 |
| 2 | 9.10 Hz, 12.0 | 9.06 Hz, 12.0 | 9.06 Hz, 12.0 | 9.06 Hz, 11.9 |
| 3 | 15.65 Hz, 5.41 | 15.58 Hz, 5.38 | 15.58 Hz, 5.38 | 15.58 Hz, 5.38 |
| 4 | 21.00 Hz, 3.20 | 20.72 Hz, 3.13 | 20.72 Hz, 3.13 | 20.86 Hz, 3.15 |

Both solvers follow the analytical transfer function within 1.4 % in frequency
(the elements' size against the wavelength, and the base's stiffness), and the
explicit run's fourth peak is closer to it than the implicit runs', which
average acceleration lengthens.

## The model and the process

```python
--8<-- "examples/verification/layered_elastic_soil_column.py:model"
```

```python
--8<-- "examples/verification/layered_elastic_soil_column.py:process"
```

The gravity stage brings the column to rest under its weight and sets the time
to zero. FemoraX balances it by dynamic relaxation; OpenSees runs the default
procedure documented on `GravityStage`.

## Running both solvers

```python
--8<-- "examples/verification/layered_elastic_soil_column.py:verify"
```

An explicit run records at its own time steps, so each surface history is
interpolated onto the same times before the two are compared and transformed.
