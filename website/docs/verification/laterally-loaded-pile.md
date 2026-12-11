---
title: Laterally Loaded Pile
icon: material/file-document-outline
---

# Laterally Loaded Pile with the Embedded Beam Interface: OpenSees and FemoraX

Femora's laterally loaded pile: a 1 m pile, 11 m long with 1 m above the
ground, in a 16 × 16 × 10 m box of elastic soil graded towards the pile, with
1 MN at its head. The pile is a line of 20 displacement-based beams tied to the
soil bricks by `model.interface.beam_solid_interface`, OpenSees'
`EmbeddedBeamInterfaceP`: at each pile node, the pile's surface must follow the
soil it is embedded in, in a weighted mean over the surface.

OpenSees enforces these conditions with a penalty. FemoraX enforces the same
conditions exactly, by expressing the pile's degrees of freedom through the
soil's. So OpenSees should approach FemoraX as its penalty grows, and the page
runs OpenSees at penalties from $10^8$ to $10^{14}$.

<div class="tutorial-actions" markdown>
[:material-code-braces: View source](https://github.com/GeotechUW/Femora/blob/main/examples/verification/laterally_loaded_pile.py){ .tutorial-action .tutorial-action--source target="_blank" rel="noopener" }
</div>

| | |
|---|---|
| **Soil** | `ElasticIsotropic`, E = 200 MPa, ν = 0.4; `stdBrick` with lumped mass |
| **Pile** | `dispBeamColumn`, elastic section (E = 10 GPa, D = 1 m), PDelta |
| **Interface** | `beam_solid_interface`, 8 points around and 4 along each element |
| **OpenSees** | A static step: Newton, UmfPack, the Penalty constraint handler of Femora's pile example |
| **FemoraX** | The exact tie; the static state reached by a damped explicit run to rest |

## Result

![Pile displacement and bending moment along the pile](../assets/verification/laterally-loaded-pile.png)

| OpenSees' penalty | Head displacement | Largest moment | Head, against FemoraX | Moment profile, against FemoraX |
|---|---|---|---|---|
| $10^{8}$ | 30.76 mm | 1,331 kN m | 3.2 | 0.90 |
| $10^{10}$ | 8.12 mm | 1,046 kN m | 0.12 | 0.10 |
| $10^{12}$ (Femora's default) | 7.38 mm | 1,021 kN m | 0.015 | 0.098 |
| $10^{14}$ | 7.28 mm | 955 kN m | $9.7 \times 10^{-4}$ | $7.1 \times 10^{-3}$ |
| FemoraX, exact | 7.28 mm | 951 kN m | | |

The moment profile's difference is the largest over the elements, as a
fraction of FemoraX's largest moment.

OpenSees converges onto FemoraX's result as its penalty grows: the exact tie is
the limit of OpenSees' interface. At Femora's default penalty the head moves
1.5 % more than in the limit and the moments differ by up to 10 % of the peak.
Smaller penalties keep OpenSees' time steps from becoming tiny in dynamic runs,
but at $10^8$ the head already moves four times as far as in the limit. FemoraX
has no penalty to choose.

Both programs show the same kink in the moment near 3 m below the ground. The
interface ties each pile node to the bricks around it, and where a brick holds
several pile nodes, the tie makes the pile's moment alternate from element to
element. FemoraX warns about it (here a brick touches up to 5 pile nodes). It is
the interface's behaviour on this mesh, not a difference between the programs.

## How each program solves it

OpenSees solves the static problem directly. FemoraX's static solvers do not
reach it with the exact tie on this mesh: the tie makes the system so poorly
conditioned that its matrix-free Krylov solver and its dynamic relaxation both
stall. FemoraX therefore reaches the same static state dynamically. The head
load is ramped up over 1 s and held (`load_const`), and the motion dies out
under mass-proportional damping on every element ($\alpha_M = 40$ s$^{-1}$)
until 3 s. Density and damping are in the model for this run only; OpenSees'
static step does not use them.

OpenSees gets its procedure through the stages' `opensees` override: the static
step in the first stage, nothing in the second. The override also gives it the
Penalty constraint handler of Femora's pile example. With the Transformation
handler of Femora's default procedure, OpenSees (955ceb0) aborts when the
analysis is wiped (`TransformationFE::~TransformationFE`) on models with
`EmbeddedBeamInterfaceP` elements.

## The model

```python
--8<-- "examples/verification/laterally_loaded_pile.py:model"
```

## The process

```python
--8<-- "examples/verification/laterally_loaded_pile.py:process"
```

## Running both programs

```python
--8<-- "examples/verification/laterally_loaded_pile.py:verify"
```
