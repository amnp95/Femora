---
title: Staged Construction
icon: material/file-document-outline
---

# Staged construction of an elastic fill

Where does an 8 m fill settle the most? If you place it all at once, the
surface moves the farthest. Place the same soil in four lifts and the
largest settlement occurs **inside the fill**.

<link rel="stylesheet" href="../../stylesheets/femora-plot.css?v=3">
<script type="module" src="../../javascripts/femora-plot.js?v=3"></script>
<script type="module" src="../../javascripts/fill-stages.js"></script>

## Follow the construction

Move the slider back to the first lift. Then add one lift at a time and
follow the point at elevation 2 m. It starts at the surface and continues
to settle as more soil is placed above it.

<div class="construction-view">
<fill-stages>
  <label><output>Lift 4 of 4</output>
    <input type="range" min="1" max="4" step="1" value="4" aria-label="Construction stage">
  </label>
  <iframe src="../../assets/viewer/viewer.html?scene=../scenes/soil-column.js%3Fv%3D2&amp;variant=construction" aria-label="Active lifts of the soil column" loading="lazy"></iframe>
  <femora-plot src="../../assets/examples/staged-construction/results.json" name="lift4" decimals="2" height="328">Settlement after four lifts.</femora-plot>
</fill-stages>
</div>

The mesh shows the original dimensions. Each color identifies one lift
of the same material. The points show downward displacement at the nodes.
Each analytical curve starts when its lift is placed. The breaks between
curves reflect different starting times. The lifts share their interface
nodes and remain in contact.

## Build the model

=== "1. Material"

    Use metres, kilonewtons and tonnes. A density of 2 tonnes/m³ gives a
    unit weight of 19.62 kN/m³. Pass the weight per unit volume to the
    brick as a negative vertical body force.

    ```python
    --8<-- "examples/construction/staged_construction.py:material"
    ```

=== "2. Mesh"

    Give each 2 m lift its own name so you can activate it later. Divide
    it into four bricks, each 0.5 m high. Merge coincident nodes where
    adjacent lifts meet.

    ```python
    --8<-- "examples/construction/staged_construction.py:mesh"
    ```

=== "3. Constraints"

    Tie the translations of the nodes at each elevation above the base.
    Each horizontal plane moves together, preventing lateral expansion.
    Fix all three translations at the base.

    ```python
    --8<-- "examples/construction/staged_construction.py:constraints"
    ```

=== "4. Recorder"

    Record nodal displacements and the six stress components in each
    brick at the end of each gravity stage.

    ```python
    --8<-- "examples/construction/staged_construction.py:recorder"
    ```

=== "5. Analysis and run"

    Femora keeps lifts scheduled for activation inactive until their
    placement step. Only the bottom lift carries weight at the start.
    Each new lift begins stress-free in the current configuration.
    The next gravity stage brings the whole active column to equilibrium.

    ```python
    --8<-- "examples/construction/staged_construction.py:analysis"
    ```

## Results

Each horizontal plane has a single vertical displacement, so one corner
node at each elevation gives the full profile. Take the last recorded
value and reverse its sign to express settlement as positive downward.

```python
--8<-- "examples/construction/staged_construction.py:results"
```

=== "Settlement"

    The final surface settles **4.081 mm**. The nodes at 4 m and 6 m
    both settle **6.413 mm**. The surface only moves during the last
    stage, while the interior nodes have already moved under earlier lifts.

    Set `staged = False` and rerun the example. All 16 bricks now carry
    their weight from the start. Surface settlement increases to **9.328 mm**.

    <femora-plot src="../../assets/examples/staged-construction/results.json" name="full" decimals="2" height="340">Settlement when the full 8 m is placed in one stage.</femora-plot>

=== "Vertical stress"

    Both construction sequences give the same final vertical stress.
    At elevation $z$, the weight of the soil above gives a compressive
    stress of $\gamma(8-z)$. The deepest brick center is 0.25 m above
    the base, where the compression is **152.055 kPa**.

    <femora-plot src="../../assets/examples/staged-construction/results.json" name="stress" decimals="2" height="340">Vertical compression at the brick centers after the final lift.</femora-plot>

??? example "Calculate the settlement by hand"
    For a laterally confined elastic column, the constrained modulus is

    $$
    M = \frac{E(1-\nu)}{(1+\nu)(1-2\nu)}.
    $$

    When the current fill height is $H$, integrating the vertical strain
    from the base to elevation $z$ gives the settlement for a single placement,

    $$
    s_0(z)=\frac{\gamma}{M}\left(Hz-\frac{z^2}{2}\right).
    $$

    Suppose the column was already $a$ metres high just before the node
    at $z$ was placed. Subtract the settlement that had already occurred
    at the old surface,

    $$
    s(z)=s_0(z)-\frac{\gamma a^2}{2M}.
    $$

    For the final surface, use $H=z=8$ m and $a=6$ m. At the shared
    node at 6 m, use $a=4$ m because that node was created with lift 3.

??? example "Run the single placement with OpenSees"
    Femora's Tcl exporter cannot express stress-free lift activation.
    To compare the full-height column, set `staged = False` before
    building the process. Replace `results = model.run()` and the
    results code with the export.

    ```python
    model.export_to_tcl("fill.tcl")
    ```

    Run OpenSees with VTKHDF support in the same directory.

    ```bash
    OpenSees fill.tcl
    ```

    Compare the last recorded gravity increment. Both runs give a
    surface settlement of **9.328 mm**.

??? example "View the complete Python script"
    ```python
    --8<-- "examples/construction/staged_construction.py:material"

    --8<-- "examples/construction/staged_construction.py:mesh"

    --8<-- "examples/construction/staged_construction.py:constraints"

    --8<-- "examples/construction/staged_construction.py:recorder"

    --8<-- "examples/construction/staged_construction.py:analysis"

    --8<-- "examples/construction/staged_construction.py:results"
    ```

**Try it yourself.** Use eight lifts of 1 m each. Keep the total height
at 8 m. How does the final surface settlement change?
