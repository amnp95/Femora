---
title: DRM Box
icon: material/file-document-outline
---

# Domain Reduction Method in a Soil Box: OpenSees and FemoraX

A 10 × 4 × 8 m box of elastic soil (0.5 m bricks) is driven by the Domain
Reduction Method. Femora's `TransferFunction` turns a Ricker pulse at the
surface into the free field of an 8 m layer over rock, and `createDRM` writes it
at the nodes of the box's outer layer of elements as an H5DRM file. The
`h5drm` pattern applies it as effective forces on that layer. Nothing inside the
box scatters the waves, so the motion inside must be the free field, and the
surface centre is compared with the free field written in the file.

<div class="tutorial-actions" markdown>
[:material-code-braces: View source](https://github.com/GeotechUW/Femora/blob/main/examples/verification/drm_box.py){ .tutorial-action .tutorial-action--source target="_blank" rel="noopener" }
</div>

| | |
|---|---|
| **Soil** | `ElasticIsotropic`, E = 200 MPa, ν = 0.4, ρ = 2,100 kg/m³ ($V_s$ = 184 m/s); `SSPbrick` |
| **Free field** | `ricker_surface` (1 g), deconvolved to the rock and propagated up through the layer |
| **Boundary** | Sides and base fixed; the DRM layer is the outer layer of elements |
| **Purpose stage** | `dynamic(final_time=0.4)` after the `h5drm` pattern |
| **Same procedure** | `dynamic(scheme="implicit", dt=0.001)`: Newmark at the file's time step in both |

## Result

![Surface acceleration of the box and the free field](../assets/verification/drm-box.png)

| Comparison | Displacement | Acceleration |
|---|---|---|
| OpenSees against FemoraX, same procedure | $2.0 \times 10^{-12}$ | $2.8 \times 10^{-10}$ |
| Either program against the free field, same procedure | $4.5 \times 10^{-4}$ | $3.9 \times 10^{-3}$ |
| FemoraX's explicit default against the free field | $4.0 \times 10^{-4}$ | $9.3 \times 10^{-3}$ |
| OpenSees against FemoraX, each program's own default | $1.9 \times 10^{-3}$ | $9.1 \times 10^{-3}$ |

Largest difference over the run at the surface centre, as a fraction of the
free field's peak.

With the same procedure the two programs agree to rounding. Both follow the
free field within a fraction of a percent; what is left is the box's own
discretization (0.5 m bricks and 1 ms steps, against the one-dimensional free
field computed in the frequency domain). OpenSees' own default is the same
Newmark procedure. FemoraX's own default runs explicit at 0.9 of the stable step
(0.6 ms), interpolating the file's samples linearly between them as OpenSees
does. It follows the free field as closely in displacement; after the pulse it
keeps a small ripple, under 1 % of the peak acceleration, which nothing in the
undamped box removes.

![Surface acceleration with each program's own default](../assets/verification/drm-box-own-defaults.png)

## The free field

```python
--8<-- "examples/verification/drm_box.py:free-field"
```

`createDRM` writes the free field's acceleration in the record's own unit (g
here) and its displacements in metres, and both programs read both datasets.
The example therefore replaces the accelerations by the displacements' second
differences. With these lumped-mass bricks the accelerations do not enter the
effective forces (the mass couples no node across the layer). With a
consistent-mass layer they do: the same box of `stdBrick` elements follows the
free field within $2.5 \times 10^{-4}$ of its peak displacement with consistent
accelerations and within $1.9 \times 10^{-3}$ with the accelerations in g, in
both programs alike (OpenSees and FemoraX agree within $1.6 \times 10^{-8}$
either way).

## The model and the process

```python
--8<-- "examples/verification/drm_box.py:model"
```

```python
--8<-- "examples/verification/drm_box.py:process"
```

The run ends at 0.4 s: the free field file ends at 0.412 s, and OpenSees
(955ceb0) stops with an HDF5 error when it reaches the file's last sample.

## Running both programs

```python
--8<-- "examples/verification/drm_box.py:verify"
```
