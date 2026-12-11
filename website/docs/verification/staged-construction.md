---
title: Staged Construction
icon: material/file-document-outline
---

# Staged Construction: FemoraX and the Closed Form

An 8 m column of elastic fill, laterally confined, is built in four lifts of
2 m. The first lift is brought to rest under its weight; then each next lift is
activated with `model.actions.activate` and the column is brought to rest again
with `model.analysis.gravity`. An activated lift is stress-free in the shape the
column has reached, so a point settles only under the weight placed after it
existed, and the top of the finished fill settles much less than the same
column loaded at once.

<div class="tutorial-actions" markdown>
[:material-code-braces: View source](https://github.com/GeotechUW/Femora/blob/main/examples/verification/staged_construction.py){ .tutorial-action .tutorial-action--source target="_blank" rel="noopener" }
</div>

| | |
|---|---|
| **Reference** | One-dimensional compression under the lifts' weight, $M = E (1 - \nu) / ((1 + \nu)(1 - 2 \nu))$ |
| **Elements** | `stdBrick`, 16 elements, laminar sides, a fixed base |
| **Process** | `gravity(plastic=False)`, then three times `activate(meshparts=...)` and `gravity(plastic=False)` |
| **OpenSees** | Not run: OpenSees has no stress-free activation, and the activation actions refuse to write Tcl |

## Result

![Settlement of the fill built in lifts and at once](../assets/verification/staged-construction.png)

| Column | Largest settlement | Closed form | Largest difference | Vertical stress |
|---|---|---|---|---|
| In four lifts | 6.413 mm at 6 m | 6.413 mm | $3.8 \times 10^{-11}$ of the peak | $2.5 \times 10^{-11}$ |
| At once | 9.328 mm at 8 m | 9.328 mm | $3.1 \times 10^{-11}$ of the peak | $2.4 \times 10^{-11}$ |

The differences are the gravity stages' tolerance ($10^{-10}$). The vertical
stress is the same in both columns, the weight above each point; the
settlements are not. Each lift's points settle from the moment the lift is
placed, so the staged profile jumps at each lift's base: a point at the base of a
lift has not felt the compression of the fill below it that happened before it
was there. The largest settlements of the staged fill, at 4 and 6 m, are near
mid-height, where a fill placed continuously settles most:
$\gamma z (H - z) / M$.

## The model and the process

```python
--8<-- "examples/verification/staged_construction.py:model"
```

```python
--8<-- "examples/verification/staged_construction.py:process"
```

An element named in an `activate` step is inactive from the start of the
analysis until that step. Nodes that only inactive elements use stay still; a
node shared with an active lift moves with it, and the new lift takes the
shared nodes' current position as its stress-free shape.

## Running FemoraX

```python
--8<-- "examples/verification/staged_construction.py:verify"
```
