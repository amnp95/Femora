---
title: Embankment Construction
icon: material/file-document-outline
---

# Embankment construction

Build a 4 m embankment on a compressible foundation in four 1 m layers
of fill, commonly called *lifts*. How much do the ground and crest settle
if you place the same fill all at once?

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js?v=3"></script>

## Follow the construction

Start with **Foundation** and add one fill layer at a time. Watch the soil beneath
the center of the embankment. Then switch between **Fill layer 4** and **All at once**.
The final geometry and weight are the same in both cases.

<div class="femora-embed">
  <iframe src="../../assets/viewer/viewer.html?scene=../scenes/embankment.js"
          title="Embankment mesh and results by construction stage"
          style="height:460px" loading="lazy"></iframe>
</div>

Set **Deformation** to **0×** for the original mesh or **1×** for the actual
movement. Try **200×** and turn on **Original mesh** to see where the ground
moves down and spreads sideways. Select **3D** to rotate the model.

Displacements are measured from the end of foundation gravity. Each brick
shows the average of its nodal values. Vertical stress includes the weight
of the foundation, with compression shown as negative. The color scale for
each quantity stays the same across stages.

Both settlement readings are on the centerline. The ground reading follows
the same node throughout construction. The surface reading follows the top
of the latest layer.

## Build the model

=== "1. Materials"

    Use metres, kilonewtons and tonnes. Both soils are elastic. The
    foundation has a Young's modulus of 30 MPa and the fill has a modulus
    of 50 MPa. Multiply each density by gravity to get the body force per
    unit volume. The negative sign points it downward.

    ```python
    --8<-- "examples/construction/embankment.py:materials"
    ```

=== "2. Mesh"

    Model a 1 m slice through the embankment. The foundation extends
    20 m on either side of the centerline and 4 m below ground level.
    Each 1 m layer steps back 2 m on each side.

    Use the same 0.5 m spacing in $x$ and $z$ throughout. The nodes line
    up at the interfaces, so merging them ties each layer to the soil below.

    ```python
    --8<-- "examples/construction/embankment.py:mesh"
    ```

=== "3. Constraints"

    Fix the bottom. Restrain motion normal to the front and back faces
    to impose plane strain. At the distant ends of the foundation, prevent
    horizontal motion and allow vertical settlement.

    ```python
    --8<-- "examples/construction/embankment.py:constraints"
    ```

=== "4. Recorder"

    Record displacement and stress from the first gravity stage onward.
    The first reading gives the settlement under the foundation's own weight.

    ```python
    --8<-- "examples/construction/embankment.py:recorder"
    ```

=== "5. Analysis and run"

    Only the foundation is active during the first gravity stage. Activate
    each fill layer on the settled surface, then run gravity again before
    placing the next layer. Each new layer starts stress-free.

    Set `staged = False` in the first tab to activate all four layers in
    one step. Both cases start with the same foundation under gravity.

    ```python
    --8<-- "examples/construction/embankment.py:analysis"
    ```

## Results

Subtract the first ground reading to measure settlement caused by the
embankment alone. The crest node starts moving when the top layer is placed.
Reverse the sign of vertical displacement so settlement is positive downward.

```python
--8<-- "examples/construction/embankment.py:results"
```

| Measurement | Four fill layers | All at once |
|---|---:|---:|
| Foundation center | 6.656 mm | 6.595 mm |
| Crest center | 1.877 mm | 8.630 mm |

The foundation has already settled **5.609 mm** at the center before
the fourth layer is placed. The new crest records none of that earlier
movement. Its smaller reading reflects when the crest came into existence.

=== "Ground settlement"

    Follow the original ground surface from left to right. Both sequences
    give nearly the same settlement beneath the center. Near the edges of
    the fill the settlement decreases, and a small zone beyond each toe
    moves upward.

    <femora-plot src="../../assets/examples/embankment/results.json" name="settlement" decimals="2" size="wide" height="265">Settlement of the original ground surface in the two construction sequences.</femora-plot>

=== "Horizontal movement"

    The ground spreads outward on both sides. At the right toe, 8 m from
    the centerline, the ground moves **1.03 mm** to the right in the
    four-layer case. Negative values indicate movement to the left.

    <femora-plot src="../../assets/examples/embankment/results.json" name="spreading" decimals="2" size="wide" height="265">Horizontal displacement of the original ground surface.</femora-plot>

??? example "View the complete Python script"
    ```python
    --8<-- "examples/construction/embankment.py:materials"

    --8<-- "examples/construction/embankment.py:mesh"

    --8<-- "examples/construction/embankment.py:constraints"

    --8<-- "examples/construction/embankment.py:recorder"

    --8<-- "examples/construction/embankment.py:analysis"

    --8<-- "examples/construction/embankment.py:results"
    ```

**Try it yourself.** Double the foundation modulus to `E=60_000` kPa and
repeat both runs. Which reading changes more, the foundation settlement
or the crest settlement?
