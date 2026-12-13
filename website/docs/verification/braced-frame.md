---
title: Steel Braced Frame
icon: material/file-document-outline
---

# Steel Braced Frame: OpenSees and FemoraX

Femora's [five-storey steel braced frame](../examples/steel-concentrically-braced-frame-3d.md)
(`SteelConcentricallyBracedFrame3D`: 3 $\times$ 3 bays, 200 force-based beams
with Steel01 fiber sections of the AISC shapes, 40 truss braces, rigid floor
diaphragms carrying the floor masses) is brought to rest under the floors'
weight by a gravity stage, then shaken by the first 10 s of the Kobe record, or
pushed by lateral loads to a base shear of 4,000 kN. The braces and members
yield in both.

<div class="tutorial-actions" markdown>
[:material-code-braces: View source](https://github.com/GeotechUW/Femora/blob/main/examples/verification/braced_frame.py){ .tutorial-action .tutorial-action--source target="_blank" rel="noopener" }
</div>

| | |
|---|---|
| **Damping** | Mass-proportional Rayleigh damping, 2 % at the first mode (1.81 Hz) |
| **Earthquake, same procedure** | A detailed transient analysis in both: Newmark (1/2, 1/4), Newton, NormDispIncr $10^{-8}$, 0.01 s |
| **Earthquake, implicit purpose stage** | `dynamic(final_time=10.0, scheme="implicit", dt=0.01)` |
| **Earthquake, own defaults** | `dynamic(final_time=10.0)`: OpenSees implicit at the record's 0.01 s, FemoraX explicit at 0.9 of its stable step (0.0003 s) |
| **Pushover** | `static(steps=40)` of lateral loads in proportion to mass and height |

## Results

![Roof displacement under the Kobe record](../assets/verification/braced-frame-earthquake.png)

![Pushover curve](../assets/verification/braced-frame-pushover.png)

| Comparison, OpenSees against FemoraX | Peak roof displacement | Largest difference |
|---|---|---|
| Earthquake, same procedure | 79.15 mm | $1.2 \times 10^{-7}$ of the peak |
| Earthquake, implicit purpose stage | 79.15 mm | $1.1 \times 10^{-6}$ |
| Earthquake, own defaults | 76.94 mm | $1.5 \times 10^{-2}$ |
| Pushover | 59.30 mm | $6.2 \times 10^{-9}$ |

With the same procedure the programs agree to the force-based beams' element
tolerance (Femora's default, $10^{-12}$): OpenSees starts each element
iteration from its last Newton iterate, FemoraX from the last converged state,
so once the fibers yield the two agree to that tolerance's effect, not to
rounding. In the implicit purpose stage each program uses its own Newton test
(OpenSees an energy increment of $10^{-8}$, FemoraX an unbalanced force of
$10^{-8}$ of the largest one). With their own defaults FemoraX runs explicit,
about 33 steps for each implicit one, and the difference is the two schemes'
time discretization.

![Roof displacement with each program's default](../assets/verification/braced-frame-earthquake-own-defaults.png)

## The model and the process

```python
--8<-- "examples/verification/braced_frame.py:model"
```

By default, `building.region` includes the floor mass nodes created by
`create_rigid_diaphragms()`. This comparison uses `include_masters_in_region=False`
to reproduce the published results. Only nodes connected to the frame elements
receive mass-proportional damping in this case.

```python
--8<-- "examples/verification/braced_frame.py:process"
```

## Running both programs

```python
--8<-- "examples/verification/braced_frame.py:verify"
```
