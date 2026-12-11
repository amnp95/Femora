---
title: RC Fiber Column
icon: material/file-document-outline
---

# Reinforced-Concrete Fiber Column: OpenSees and FemoraX

A 3 m cantilever column with a 0.5 m square section carries an axial load of
1,000 kN, then lateral loads at its top in force-controlled half cycles: to
+50 kN, −50 kN, +110 kN, −110 kN and back to zero. The section is a fiber
section of `Concrete02` core and cover and eight `Steel01` bars; the column is
three force-based beams with PDelta. The concrete cracks in the first cycle and
the bars approach yield in the second.

<div class="tutorial-actions" markdown>
[:material-code-braces: View source](https://github.com/GeotechUW/Femora/blob/main/examples/verification/rc_fiber_column.py){ .tutorial-action .tutorial-action--source target="_blank" rel="noopener" }
</div>

| | |
|---|---|
| **Section** | 64 core and 28 cover fibers (`Concrete02`), 8 bars (`Steel01`), elastic torsion |
| **Elements** | `forceBeamColumn`, 5 Lobatto points, `maxIters=30, tol=1e-16`, PDelta |
| **Purpose stages** | `gravity()`, then for each half cycle `set_time(0)`, a load pattern and `static(steps=...)` |
| **Same procedure** | Detailed static analyses in both: Newton, NormUnbalance $10^{-8}$ kN, LoadControl, `loadConst` |

## Result

![Base shear against top displacement](../assets/verification/rc-fiber-column.png)

| Comparison, OpenSees against FemoraX | Top displacement | Base shear |
|---|---|---|
| Same procedure | $6.5 \times 10^{-11}$ | $1.2 \times 10^{-10}$ |
| Purpose stages | $1.1 \times 10^{-5}$ | $1.1 \times 10^{-4}$ |

Largest difference over the 128 load steps, as a fraction of the peak (7.66 mm,
110 kN).

With the same procedure the two programs agree to their solvers' rounding. With
the purpose stages each uses its own Newton test: OpenSees' default static
procedure stops at an energy increment of $10^{-8}$, which leaves up to
0.012 kN of the applied load unbalanced; FemoraX stops at an unbalanced force of
$10^{-8}$ of the largest applied one ($10^{-5}$ kN). The base shear recorded by
OpenSees therefore differs from the applied load by up to 0.012 kN, and the
displacements by $1.1 \times 10^{-5}$ of the peak.

The element tolerance matters too: with Femora's default for force-based beams
(`maxIters=10, tol=1e-12`) the two programs agree only to that tolerance's
effect, because OpenSees starts each element iteration from its last Newton
iterate and FemoraX from the last converged state.

## The section

```python
--8<-- "examples/verification/rc_fiber_column.py:section"
```

## The model and the process

```python
--8<-- "examples/verification/rc_fiber_column.py:model"
```

Each half cycle is a new load pattern of the change in lateral load on a
linear time series, applied from pseudo-time 0 to 1; the static stage holds
it afterwards, so the patterns add up.

```python
--8<-- "examples/verification/rc_fiber_column.py:process"
```

## Running both programs

```python
--8<-- "examples/verification/rc_fiber_column.py:verify"
```
