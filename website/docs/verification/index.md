---
title: Verification overview
icon: material/check-decagram-outline
---

# Verification: OpenSees and FemoraX

Select a model to see its results and how the comparison was made.
Each row reports one response. The difference is expressed as a fraction
of the reference peak unless the row specifies another reference.

| Model | Response and reference | Largest difference |
|---|---|---:|
| [Elastic cantilever](../tutorials/elastic-cantilever.md) | Tip deflection against beam theory | $1.2 \times 10^{-15}$ |
| [Layered elastic soil column](../examples/layered-elastic-soil-column.md#comparison) | Surface acceleration against OpenSees, matched Newmark steps | $2 \times 10^{-10}$ |
| [Nonlinear layered soil column](../examples/nonlinear-layered-soil-column.md#comparison) | Surface acceleration against OpenSees, matched procedure | $6.3 \times 10^{-4}$ |
| [Steel braced frame](braced-frame.md) | Earthquake roof displacement against OpenSees, matched procedure | $1.2 \times 10^{-7}$ |
| [RC fiber column](rc-fiber-column.md) | Top displacement against OpenSees, matched procedure | $6.5 \times 10^{-11}$ |
| [Staged construction](staged-construction.md) | Settlement over four lifts against the closed form | $3.8 \times 10^{-11}$ |
| [Uniform damping](uniform-damping.md) | 10 Hz oscillator history using the OpenSees filter fit | $3.7 \times 10^{-11}$ |
| [Laterally loaded pile](../examples/laterally-loaded-pile.md#comparison) | Head displacement with OpenSees penalty $10^{12}$ against the FemoraX exact tie | 0.015 |
| [DRM box](drm-box.md) | Surface acceleration against OpenSees, normalized by the free-field peak | $2.8 \times 10^{-10}$ |

The choice of time integration matters. For the elastic column, the
[comparison with solver defaults](../examples/layered-elastic-soil-column.md#comparison)
shows how the difference changes when FemoraX uses explicit integration
and OpenSees uses implicit integration.

??? example "Cantilever comparison on TACC"
    [View the original load–deflection plot](../assets/verification/elastic-cantilever.png).

    | Solver | Tip deflection (m) | Largest difference from $P L^3 / (3 E I)$ over the ten steps |
    |---|---|---|
    | OpenSees | $-8.000000002 \times 10^{-4}$ | $2.2 \times 10^{-15}$ |
    | FemoraX | $-8.000000002 \times 10^{-4}$ | $1.2 \times 10^{-15}$ |

The comparison scripts live in `examples/verification/`. For run times and
model sizes, see [Performance and Scaling](performance-and-scaling.md).
