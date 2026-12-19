---
title: Rotated Two-Pile Bent
icon: material/file-document-outline
---

# Rotated Two-Pile Bent

This example applies the same base motion to four configurations of a
two-pile aluminum bent. The bent's plan orientation rotates relative to the shaking direction,
and the assigned pile yield strength also follows the thesis validation cases.
It therefore compares those four configurations, not the isolated effect of
rotation.

The bent assembly is rotated about the vertical axis to four angles:
0 deg (aligned along the global-x shaking direction), 30 deg, 60 deg, and 90 deg
(oriented transversely to shaking). The input motion stays in global x.
Each orientation is an independent case: set `ANGLE` in the script to 0, 30,
60, or 90 and run it once per angle.

<div class="tutorial-actions" markdown>
[:material-code-braces: View source](https://github.com/GeotechUW/Femora/blob/main/examples/soil_structure_interaction/rotated_two_pile_bent.py){ .tutorial-action .tutorial-action--source target="_blank" rel="noopener" }
</div>

## Model

![Rotated two-pile bent geometry schematic](../assets/examples/rotated-two-pile-bent/model.svg)

The domain is a 30 m by 30 m soil block extending 28 m deep. Standard brick
elements (`stdBrick`) use 1 m horizontal spacing. Vertically, the mesh has
7 elements from -28 to -14.3 m, 13 from -14.3 to -1 m, and one from -1 to 0 m.
All three parts use a drained, pressure-dependent multi-yield soil material.
The boundaries enforce laminar shear-box kinematic constraints
along depth, simulating a physical shaking box rather than an infinite
domain with absorbing boundaries. This is a drained solid-element model,
not a coupled pore-pressure or liquefaction analysis.
[OpenSees material reference](https://opensees.berkeley.edu/OpenSees/manuals/usermanual/1550.htm).

The structure consists of:

- **Hollow circular aluminum piles:** Two vertical piles extending from
  $z = -14.3\text{ m}$ to $z = +5.6\text{ m}$ ($19.9\text{ m}$ total length,
  discretized into 22 displacement-based beam-column elements: 13 in the
  coupled soil, one in the uncoupled top metre, six above ground, and two
  inside the cap). Below $-1\text{ m}$ each element spans one soil element
  layer, so the pile nodes lie on the soil layer faces. The section is
  modeled using a fiber discretization with aluminum properties ($E = 68.9\text{ GPa}$,
  $\nu = 0.33$), outer
  radius $r_o = 0.4953\text{ m}$, and inner radius $r_i = 0.449072\text{ m}$.
  The validation configuration uses $F_y = 255\text{ MPa}$ at 0 and 90 degrees,
  and $130\text{ MPa}$ at 30 and 60 degrees. Thus the four responses differ in
  both orientation and assigned strength, not orientation alone. In the
  reference configuration, piles are centered at $x = \pm 3.809\text{ m}$, $y = 0$.
- **Solid aluminum cap:** A solid 3D brick mesh ($11.44\text{ m} \times 6.24\text{ m} \times 3.38\text{ m}$,
  from $z = 3.9\text{ m}$ to $z = 7.28\text{ m}$) rather than a 1D line beam.
  The cap provides distributed structural mass and stiffness directly through
  its solid continuum elements. Its density is $2700\text{ kg/m}^3$; its brick
  mass matrix is lumped, with no separate point mass added. The piles carry a
  mass per length: aluminum ($2700\text{ kg/m}^3$ times the section area)
  below grade and an effective $909\text{ kg/m}$ above it.
  The pile beam elements use a `PDelta` geometric transformation.
- **Embedded beam-solid interfaces:** The two piles couple to soil below
  $z=-1\text{ m}$ and separately to the cap. The upper 1 m of soil remains in
  the model but is intentionally **not coupled to the piles**, representing an
  approximately one-diameter free length below grade. This is a zero-transfer
  idealization, not a gap-contact law that can re-engage.

The soil has 5.47% Uniform damping over 0.541-8.46 Hz, and the pile/cap
region 6% Uniform damping over 0.5-15 Hz. These are prescribed model
parameters, not values calibrated by this example.

!!! warning "Interface Sampling Radius vs. Physical Outer Radius"
    The physical pile outer radius is $0.4953\text{ m}$, while the interface
    sampling radius follows the thesis value $1.181 / 2 = 0.5905\text{ m}$.
    The larger sampling radius is intentional and must not be interpreted as
    the pile's structural section radius.

!!! note "SI Unit Conversions"
    All input parameters are converted to consistent SI units ($\text{m}$, $\text{N}$,
    $\text{kg}$, $\text{s}$). The soil reference shear modulus is $G = 3.81 \times 10^7\text{ Pa}$
    and bulk modulus is $K = 6.48 \times 10^7\text{ Pa}$ at a reference mean stress
    $p'_r = 80\text{ kPa}$ (with atmospheric pressure $p_a \approx 101\text{ kPa}$).
    The pressure threshold `liquefac1` is 5,000 Pa and `pa` is 101,000 Pa.
    Pressure-valued defaults must use the same units as the moduli.

## Base Excitation and Analysis Stages

The model uses a prescribed global-$x$ base acceleration from the input
record `CFG2_ax_base_02g_avg.acc` (4,096 samples at $\Delta t = 0.0127\text{ s}$).
Scaled by $+9.81\text{ m/s}^2$, the record has an actual peak base acceleration
of approximately $0.286\text{ g}$, not exactly 0.2 g despite its filename.
Event and processing metadata are not supplied, so we do not assign this
record an earthquake name.

The analysis states what each stage is for; Femora decides how:

1. **Settle soil:** the soil alone comes to rest under its weight with its
   material in the elastic stage. The piles and cap are not in the model yet:
   their first action is their activation, so they start inactive.
2. **Install piles and cap:** the bent is activated on the settled soil. It
   starts stress-free, and the interfaces tie it to the soil and the cap from
   this moment, without force.
3. **Balance soil and bent:** the model comes to rest with the bent's weight,
   then the soil switches to its own law and comes to rest again. The weight
   is held and the clock is reset to 0 s.
4. **Shake:** the 50 s base motion, explicitly, at 0.9 of the stable step
   Femora computes.

Femora brings the model to rest by dynamic relaxation and stops a stage that
does not reach equilibrium.

Recorded displacements under uniform base excitation represent motion relative
to the moving base. Raw histories retain the initial offset from gravity
settlement. They are not absolute ground-plus-structure motion.
[OpenSees uniform excitation reference](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/pattern/uniformExcitationPattern.html).

## Model Construction

The tabs below present the core model construction blocks from
`rotated_two_pile_bent.py`.

=== "1. Soil"

    Construct the three soil mesh parts using standard brick elements and
    one pressure-dependent multi-yield material throughout.

    ```python
    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:soil"
    ```

=== "2. Piles"

    Define the hollow circular fiber section, `PDelta` transformation, and
    the soil, top, free, and cap beam segments for both piles.

    ```python
    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:piles"
    ```

=== "3. Cap"

    Discretize the elevated solid cap using continuum brick elements and apply
    the specified orientation rotation about the vertical axis.

    ```python
    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:cap"
    ```

=== "4. Interfaces"

    Couple the buried piles below -1 m to soil and the upper pile segments
    separately to the cap. Leave the upper 1 m soil mesh uncoupled to the piles.

    ```python
    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:interfaces"
    ```

=== "5. Excitation"

    Define the sampled motion and the uniform-excitation pattern. The process
    adds this pattern after gravity. Self-weight remains assigned through
    element body forces; neither the deformed configuration nor the material
    state is reset.

    ```python
    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:excitation"
    ```

=== "6. Recorders"

    Record the motion of the whole model, and the end forces of every member
    of the structural region. Both are VTKHDF files.

    ```python
    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:recorders"
    ```

=== "7. Stages"

    Settle the soil, install the bent, balance both, and shake.

    ```python
    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:analysis"
    ```

## Results

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js"></script>

Each angle was run once for the full 50 s, and the plots compare the 10-40 s
of strong shaking with the shake-table measurements. The experiment's clock
starts 11.45 s before the record. Recorded accelerations are relative to the
base, so the base record is added back before comparing.

=== "Free-Field Soil Response"

    The computed soil follows the measured phases through the strong shaking.
    Near the surface it shakes a little more than the test: its peaks are
    1.13, 1.17 and 1.23 times the measured ones at 0.5, 2.6 and 5.88 m depth,
    and 0.97 times at 21 m. The curves come from the 0 degree run; at the
    other angles the peak at 0.5 m depth is 0.40-0.41 g instead of 0.43 g.

    <femora-plot src="../../assets/examples/rotated-two-pile-bent/free_field.json" name="soil_ax_soilTop_global" size="full" height="190" decimals="2">Soil acceleration at 0.5 m depth.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/free_field.json" name="soil_ax_fixSoil_global" size="full" height="190" decimals="2">Soil acceleration at 2.6 m depth.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/free_field.json" name="soil_ax_tipSoil_global" size="full" height="190" decimals="2">Soil acceleration at 5.88 m depth.</femora-plot>
    <femora-plot src="../../assets/examples/rotated-two-pile-bent/free_field.json" name="soil_ax_soilBottom_global" size="full" height="190" decimals="2">Soil acceleration at 21 m depth.</femora-plot>

    From top to bottom: 0.5, 2.6, 5.88 and 21 m depth, 10 m from the bent.
    Each curve is the mesh node nearest the sensor, without interpolation.

=== "Bent-Top Acceleration"

    The computed bent-top peaks are within about 20 % of the measured ones:
    0.42 g against 0.45 g at 0 degrees; 0.37 g and 0.086 g against 0.46 g and
    0.082 g at 30 degrees; 0.26 g and 0.15 g against 0.29 g and 0.19 g at
    60 degrees; 0.19 g against 0.17 g at 90 degrees.

    === "0 deg"

        <femora-plot src="../../assets/examples/rotated-two-pile-bent/bent_top.json" name="bent_000_x" size="full" height="220" decimals="2">Bent-top acceleration along the bent's local x at 0 degrees.</femora-plot>

    === "30 deg"

        <femora-plot src="../../assets/examples/rotated-two-pile-bent/bent_top.json" name="bent_030_x" size="full" height="220" decimals="2">Bent-top acceleration along the bent's local x at 30 degrees.</femora-plot>
        <femora-plot src="../../assets/examples/rotated-two-pile-bent/bent_top.json" name="bent_030_y" size="full" height="220" decimals="2">Bent-top acceleration along the bent's local y at 30 degrees.</femora-plot>

    === "60 deg"

        <femora-plot src="../../assets/examples/rotated-two-pile-bent/bent_top.json" name="bent_060_x" size="full" height="220" decimals="2">Bent-top acceleration along the bent's local x at 60 degrees.</femora-plot>
        <femora-plot src="../../assets/examples/rotated-two-pile-bent/bent_top.json" name="bent_060_y" size="full" height="220" decimals="2">Bent-top acceleration along the bent's local y at 60 degrees.</femora-plot>

    === "90 deg"

        <femora-plot src="../../assets/examples/rotated-two-pile-bent/bent_top.json" name="bent_090_y" size="full" height="220" decimals="2">Bent-top acceleration along the bent's local y at 90 degrees.</femora-plot>

    The upper plot of each angle is along the bent's local x, the lower one
    along its local y. The probe is the mesh node nearest the cap-top
    center.

    !!! warning "Experimental component conventions"
        The transverse experimental channel is named `ay_global`, whereas the
        numerical curve uses bent-local y. Its measurement-axis convention needs
        confirmation before interpreting transverse agreement quantitatively.

    ??? example "Read the accelerations"
        ```python
        --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:accelerations"
        ```

=== "Pile Bending Moments"

    Above the ground the computed envelopes agree with the gauges within
    about 20 %. At the ground surface, where the moment is small and changes
    sign, the differences are larger. Below the ground the computed moments
    are 12-35 % smaller than measured in the upper 4 m, and generally smaller
    still at the deeper gauges, where the moments are small.

    A few measured channels disagree with their neighbours: at 60 degrees the
    Mxx gauge at 2.65 m reads about 10,000 kN m; at 90 degrees the gauges at
    0.78, 0 and -3.64 m reach 6,500-10,000 kN m on one side only, and the
    gauge at -1.04 m reads about 100 kN m between gauges of about 2,000 kN m.
    These channels set the axis range of their plots. We have not confirmed
    whether they are faulty.

    === "0 deg"

        <femora-plot src="../../assets/examples/rotated-two-pile-bent/moments.json" name="moment_000_Myy" size="standard" decimals="0">Left-pile moment about the bent's local y at 0 degrees.</femora-plot>

    === "30 deg"

        <femora-plot src="../../assets/examples/rotated-two-pile-bent/moments.json" name="moment_030_Myy" size="standard" decimals="0">Left-pile moment about the bent's local y at 30 degrees.</femora-plot>
        <femora-plot src="../../assets/examples/rotated-two-pile-bent/moments.json" name="moment_030_Mxx" size="standard" decimals="0">Left-pile moment about the bent's local x at 30 degrees.</femora-plot>

    === "60 deg"

        <femora-plot src="../../assets/examples/rotated-two-pile-bent/moments.json" name="moment_060_Myy" size="standard" decimals="0">Left-pile moment about the bent's local y at 60 degrees.</femora-plot>
        <femora-plot src="../../assets/examples/rotated-two-pile-bent/moments.json" name="moment_060_Mxx" size="standard" decimals="0">Left-pile moment about the bent's local x at 60 degrees.</femora-plot>

    === "90 deg"

        <femora-plot src="../../assets/examples/rotated-two-pile-bent/moments.json" name="moment_090_Mxx" size="standard" decimals="0">Left-pile moment about the bent's local x at 90 degrees.</femora-plot>

        The elevations of the 90-degree gauges are not confirmed against the
        test report.

    The line is the largest and smallest moment at each element end over the
    whole 50 s; the markers are the measured envelopes. Elevations are from
    the ground surface, for the model and the gauges alike; the cap's base is
    at 3.9 m. Each gauge reads the moment of the element it lies in, which
    varies linearly between the element's ends.

    ??? example "Compare the moments at the gauges"
        ```python
        --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:moments"
        ```

These comparisons show the model's remaining differences from the
experiment, not exact agreement or complete validation.

## Run the Example

Set `ANGLE` near the top of the script, then run it from the repository root:

```bash
python examples/soil_structure_interaction/rotated_two_pile_bent.py
```

```python
--8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:configuration"
```

Alone on one NVIDIA H200 GPU an angle takes under 15 minutes, by its step
time; the four angles on this page shared one GPU and took 41-50 minutes
each. Each angle runs in
its own folder under
`example_outputs/rotated_two_pile_bent`, and the last cells print and plot
the comparisons with the experiment:

```python
--8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:run"
```

To update the plots on this page after running the four angles:

```bash
python scripts/rotated_bent_plots.py example_outputs/rotated_two_pile_bent
```

??? example "View the complete Python script"
    ```python
    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:configuration"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:soil"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:piles"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:cap"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:interfaces"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:excitation"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:recorders"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:analysis"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:run"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:accelerations"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:moments"

    --8<-- "examples/soil_structure_interaction/rotated_two_pile_bent.py:plot"
    ```
