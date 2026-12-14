---
title: Uniform Damping
---

# Uniform damping

Two cantilevers have the same height, the same tip mass and the same
5% damping target. Shake their bases together and the stiffer one
comes to rest much sooner. Does it have more damping?

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js?v=3"></script>

## Count the cycles

Compare the first nine positive peaks of each tip displacement. Start
each curve at 100% of its first peak. After four cycles, both tips
reach about 28% of their starting amplitude.

<femora-plot src="../../assets/tutorials/uniform-damping/results.json" name="decay" decimals="1" height="275">Peak amplitudes fall to about 8% after eight cycles.</femora-plot>

The 10 Hz cantilever completes those four cycles in about 0.4 seconds.
The 1 Hz cantilever takes about 4 seconds. Uniform damping aims for the
same damping ratio across a frequency band, so the two curves nearly
coincide when you count cycles.

## Build the model

=== "1. Uniform damping"

    Set the target to 5% between 0.5 and 20 Hz. Both cantilevers belong
    to the same element region, so they share this damping model.

    ```python
    --8<-- "examples/tutorials/uniform_damping.py:damping"
    ```

=== "2. 1 Hz cantilever"

    Build a 3 m cantilever at $x=0$ with a 10 t tip mass. Use metres,
    kilonewtons, tonnes and seconds throughout the model.

    For a tip mass $m$ and an undamped frequency $f$, the lateral
    stiffness is $k=m(2\pi f)^2$. A cantilever has $k=3EI/L^3$.
    Solve for $I$ to tune the beam to 1 Hz. Divide it into four elastic
    elements and assign them to the damped region.

    ```python
    --8<-- "examples/tutorials/uniform_damping.py:slow"
    ```

=== "3. 10 Hz cantilever"

    Place the second cantilever 5 m to the right. Keep the same height,
    tip mass and elastic modulus. Increasing the frequency from 1 Hz
    to 10 Hz requires **100 times the bending stiffness**. Compare the
    calculation of `inertia` with the previous tab.

    ```python
    --8<-- "examples/tutorials/uniform_damping.py:fast"
    ```

=== "4. Assembly and constraints"

    Assemble both beams in one model. Fix all three translations and
    all three rotations at the two base nodes where $z=0$.

    ```python
    --8<-- "examples/tutorials/uniform_damping.py:assembly"
    ```

=== "5. Loading"

    Apply a half-sine acceleration pulse in the $x$ direction. It peaks
    at 1 m/s² and ends after 0.05 s. The base acceleration then stays
    at zero while the tips vibrate freely.

    ```python
    --8<-- "examples/tutorials/uniform_damping.py:pulse"
    ```

=== "6. Recorder"

    Record displacement every 0.002 s. That gives 50 samples per
    undamped cycle of the faster beam.

    ```python
    --8<-- "examples/tutorials/uniform_damping.py:recorder"
    ```

=== "7. Analysis and run"

    Use the same time step for the analysis and the recorder. Run for
    10 s so the slower beam also completes several cycles.

    ```python
    --8<-- "examples/tutorials/uniform_damping.py:analysis"
    ```

## Results

Switch between the beams and check the time axis. Each plot shows the
first few swings after the bases start moving.

=== "1 Hz"

    <femora-plot src="../../assets/tutorials/uniform-damping/results.json" name="slow" series="Femora" decimals="2" size="wide" height="265">Tip displacement of the 1 Hz cantilever.</femora-plot>

=== "10 Hz"

    <femora-plot src="../../assets/tutorials/uniform-damping/results.json" name="fast" series="Femora" decimals="2" size="wide" height="265">Tip displacement of the 10 Hz cantilever.</femora-plot>

To measure damping, take the positive peaks after 0.1 s. Discard peaks
below 0.1% of the largest one to avoid fitting the tail of the signal.
The logarithm of peak amplitude decreases almost linearly with cycle
number. The negative slope gives the logarithmic decrement $\delta$.

$$
\zeta = \frac{\delta}{\sqrt{4\pi^2 + \delta^2}}
$$

```python
--8<-- "examples/tutorials/uniform_damping.py:results"
```

The measured damping ratios are **5.00% at 1 Hz** and **5.05% at 10 Hz**.
The 5% target describes the damping ratio. The peak amplitude drops by
about 27% per cycle.

<details class="example" id="comparison" markdown="1">
<summary>Run the same model with OpenSees</summary>

Replace `results = model.run()` and the remaining Python code with the export.

```python
model.export_to_tcl("damping.tcl")
```

Run OpenSees with VTKHDF support in the same directory.

```bash
OpenSees damping.tcl
```

<femora-plot src="../../assets/tutorials/uniform-damping/results.json" name="slow" decimals="2" size="wide" height="265">1 Hz cantilever with each solver’s default settings.</femora-plot>

<femora-plot src="../../assets/tutorials/uniform-damping/results.json" name="fast" decimals="2" size="wide" height="265">10 Hz cantilever with each solver’s default settings.</femora-plot>

| Undamped frequency | Femora | OpenSees |
|---|---:|---:|
| 1 Hz | 5.000% | 4.385% |
| 10 Hz | 5.051% | 3.757% |

The two solvers fit the damping filters differently. The default OpenSees
convergence test also stops early for these small motions. With the
OpenSees filter fit and a tighter displacement test in both solvers,
the histories agree to within $3.7\times10^{-11}$ of the peak.
See the [matched comparison](../verification/uniform-damping.md) for the
settings and measured frequencies.

</details>

<script defer src="../../javascripts/comparison.js"></script>

??? example "View the complete Python script"
    ```python
    --8<-- "examples/tutorials/uniform_damping.py:damping"

    --8<-- "examples/tutorials/uniform_damping.py:slow"

    --8<-- "examples/tutorials/uniform_damping.py:fast"

    --8<-- "examples/tutorials/uniform_damping.py:assembly"

    --8<-- "examples/tutorials/uniform_damping.py:pulse"

    --8<-- "examples/tutorials/uniform_damping.py:recorder"

    --8<-- "examples/tutorials/uniform_damping.py:analysis"

    --8<-- "examples/tutorials/uniform_damping.py:results"
    ```

**Try it yourself.** Change `dampingRatio` to `0.02` and run the model
again. How much of the first peak remains after four cycles?
