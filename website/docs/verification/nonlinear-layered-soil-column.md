---
title: Nonlinear Layered Soil Column
icon: material/file-document-outline
---

# Nonlinear Layered Soil Column: OpenSees and FemoraX

Femora's [nonlinear layered soil column](../examples/nonlinear-layered-soil-column.md)
(18 m; dense Ottawa, loose Ottawa and dense Monterey sands as
`PressureDependMultiYield` materials; 3 % Rayleigh damping) is built with purpose
stages: a gravity stage that balances the column elastically, switches the sands
to their own law and balances it again, then 20 s of the base frequency sweep.
The loose sand liquefies in part and its stress-strain loops widen as the sweep
passes the column's frequencies.

<div class="tutorial-actions" markdown>
[:material-code-braces: View source](https://github.com/GeotechUW/Femora/blob/main/examples/verification/nonlinear_layered_soil_column.py){ .tutorial-action .tutorial-action--source target="_blank" rel="noopener" }
</div>

| | |
|---|---|
| **Elements** | `SSPbrick`, a 1 m $\times$ 1 m laminar column, 25 elements |
| **Process** | `gravity()`, the sweep (`uniform_excitation`), a dynamic stage to 20 s |
| **Same procedure** | A detailed transient analysis in both: Newmark (1/2, 1/4), Newton, EnergyIncr $10^{-8}$, 0.001 s |
| **Implicit purpose stage** | `dynamic(..., scheme="implicit", dt=0.001)`: Newmark with Newton, each program with its own Newton test |
| **Own defaults** | `dynamic(final_time=20.0)`: OpenSees implicit at 0.001 s, FemoraX explicit at 0.9 of its stable step |

## Results

![Surface acceleration with the same procedure](../assets/verification/nonlinear-soil-column-acceleration-same-procedure.png)

![Stress-strain loops of the loose sand with the same procedure](../assets/verification/nonlinear-soil-column-loop-same-procedure.png)

| Comparison, OpenSees against FemoraX | Surface acceleration | Loose sand $\tau_{zx}$ | Loose sand $\gamma_{zx}$ |
|---|---|---|---|
| Same procedure | $6.3 \times 10^{-4}$ | $2.8 \times 10^{-4}$ | $9.4 \times 10^{-5}$ |
| Implicit purpose stage | $2.3 \times 10^{-3}$ | $8.2 \times 10^{-4}$ | $1.5 \times 10^{-4}$ |
| Own defaults | $1.5 \times 10^{-2}$ | $5.7 \times 10^{-3}$ | $1.5 \times 10^{-3}$ |

Largest difference over 20 s, as a fraction of the peak.

**Why the same procedure does not agree to rounding.** Until the sand yields
(about 2 s) the two programs agree within $10^{-14}$, and the gravity stresses
within $2 \times 10^{-9}$. Once it yields, the response depends on where Newton
stops: FemoraX alone moves by $1.3 \times 10^{-3}$ of the peak acceleration
between an energy test of $10^{-8}$ and one of $10^{-10}$, more than the
difference between the two programs at the same test, and neither program
converges much below $10^{-10}$ in this column (the multi-yield tangent is not
the consistent one). So the two agree to the effect of their Newton tolerance;
the test of this page allows $2 \times 10^{-3}$.

**The implicit purpose stage** asks both programs for Newmark with Newton at
the same step, but each uses its own Newton test: OpenSees an energy increment
of $10^{-8}$, FemoraX an unbalanced force of $10^{-8}$ of the largest one, with
substeps for a step that does not converge (7 of 20,000 here).

**Own defaults.** FemoraX runs its explicit scheme, at a step that shortens as
the sand stiffens under confinement (from 0.00070 s to 0.00058 s here); the
difference from OpenSees' implicit run is the two schemes' time discretization.

![Surface acceleration with each program's default](../assets/verification/nonlinear-soil-column-acceleration-own-defaults.png)

## The model and the process

```python
--8<-- "examples/verification/nonlinear_layered_soil_column.py:model"
```

```python
--8<-- "examples/verification/nonlinear_layered_soil_column.py:process"
```

## Running both programs

```python
--8<-- "examples/verification/nonlinear_layered_soil_column.py:verify"
```
