---
title: Foundation Contact and Separation
icon: material/file-document-outline
---

# Foundation Contact and Separation

This example sets a concrete foundation block 1 m deep in elastic soil and
connects the two bodies with frictional node-to-solid contact. Gravity closes
the interface, and a lateral load at the top of the block then rocks it. One
script builds the same foundation four ways: the soil is either excavated
around the block or left in place, and the contact acts either on the base
alone or on the base and the four buried sides. Comparing the four responses
shows what each modeling choice changes.

## Model

<div class="femora-embed">
  <iframe src="../../assets/viewer/viewer.html?scene=../scenes/embedded-block-contact.js&amp;data=../examples/embedded-block-contact/mesh.json"
          title="Interactive mesh of the soil, the block and every contact normal"
          style="height:460px" loading="lazy"></iframe>
</div>

Choose the soil and the contact case. The model is cut at y = 0 so that the pit
shows; clear "Cut at y = 0" to see the whole model, and lower the soil opacity
to see the contacts inside it. Each arrow is one contact element: it ends at a
block node and points from the soil to the block, the direction the element
uses as its normal. Select a part or a face in the list to hide or show it.

<div class="femora-boundary-schematic">
--8<-- "website/docs/assets/examples/embedded-block-contact/model.svg"
</div>

The soil domain is 5 m wide and 5 m deep. The 2 m concrete block stands in a
1 m pit, with its top 1 m above the ground. The soil is one block of 0.25 m
bricks, so brick faces lie on the walls and the floor of the pit; the block has
0.5 m bricks, so every block node on a buried face lies on a soil node. In the
excavated cases the soil bricks inside the pit are removed, and the block fills
the hole. Otherwise they stay, and the block overlaps them: a common shortcut
when the soil mesh is not made to fit the foundation.

**How Femora sees the normals.** Each `node_interface` call selects the block
surface nodes whose outward face normal lies within `filter_tolerance` of its
`normal_filter`, and keeps those that lie inside a soil element. Each kept node
gets a contact element whose normal is `normal_filter` reversed, from the soil
to the block, as `EmbeddedNodeContact` expects. A node on an edge belongs to
two faces, so it gets one element from each face's interface, with two
different normals; a corner node gets three. Only nodes in the soil take part:
25 on the base, and on the sides the three rows at z = -1, -0.5 and 0 m, 60
side contacts in all. `contact_bottom.plot(show_normals=True)` draws one
interface's selection and normals.

## Worked Workflow

=== "1. Choose the case"

    `EXCAVATED` and `SIDE_CONTACT` select one of the four cases, and each case
    writes to its own directory. The walkthrough follows the realistic case:
    the pit excavated and every buried face in contact.

    ```python
    --8<-- "examples/soil_structure_interaction/embedded_block_contact.py:configuration"
    ```

=== "2. Build the soil and the block"

    The soil is one block of bricks. When the soil is excavated, the bricks
    whose centers lie inside the pit are removed. Both bodies use lumped mass
    because the lateral stage uses explicit integration.

    ```python
    --8<-- "examples/soil_structure_interaction/embedded_block_contact.py:mesh"
    ```

=== "3. Connect the block to the soil"

    The section is assembled without merging points: merging would tie the
    block to the soil and prevent opening or sliding. `contact=True` selects
    frictional contact instead of the tied embedded formulation. `Kn` controls
    normal penetration, `Kt` controls tangential compliance, and `mu` is the
    friction coefficient. With `int_type=0` the contact state, open or closed,
    is updated within each step, as the explicit lateral stage needs.

    ```python
    --8<-- "examples/soil_structure_interaction/embedded_block_contact.py:contact"
    ```

=== "4. Define the load"

    The 80 kN load is spread over the 25 top nodes and rises along a smooth
    ramp over one second. Its resultant acts 2 m above the base. It stays below
    the base's friction capacity of 0.5 times the block's 196 kN weight, so no
    case slides away and the differences come from the contact layout alone.

    ```python
    --8<-- "examples/soil_structure_interaction/embedded_block_contact.py:loading"
    ```

=== "5. Run"

    The process holds every stage in order. The gravity stage brings the soil
    and the block to rest under their self-weight with the contact closed,
    holds that state and resets the time to zero. The recorder starts, the load
    ramps, and the dynamic stage rocks the block. `model.run()` runs the whole
    process.

    ```python
    --8<-- "examples/soil_structure_interaction/embedded_block_contact.py:analysis"
    --8<-- "examples/soil_structure_interaction/embedded_block_contact.py:run"
    ```

## What The Choices Change

The four cases share the mesh, the materials and the load; only the
excavation and the contact faces change. The results come from four runs of
the script, one per setting of `EXCAVATED` and `SIDE_CONTACT`; the
postprocessor reads the newest run of each case and writes the movie. The plots
show the top of the block, the opening under the base at the end of the load,
and the share of the load that the side walls carry through normal pressure.

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js"></script>

<femora-plot src="../../assets/examples/embedded-block-contact/response.json" name="slide" size="full" legend="only">Legend of the four cases.</femora-plot>
<div class="plot-row plot-cols-2">
<femora-plot src="../../assets/examples/embedded-block-contact/response.json" name="slide" size="full" height="240" decimals="3" legend="none">Block top, x displacement, for the four cases.</femora-plot>
<femora-plot src="../../assets/examples/embedded-block-contact/response.json" name="tilt" size="full" height="240" decimals="3" legend="none">Block tilt toward the load for the four cases.</femora-plot>
</div>
<div class="plot-row plot-cols-2">
<femora-plot src="../../assets/examples/embedded-block-contact/response.json" name="base_gap" size="full" height="240" decimals="3" legend="none">Opening under the base along y = 0 at the end of the load.</femora-plot>
<femora-plot src="../../assets/examples/embedded-block-contact/response.json" name="wall_share" size="full" height="240" decimals="1" legend="none">Share of the lateral load carried by the side walls.</femora-plot>
</div>

| Case | Top slide | Tilt | Heel uplift | Open base contacts | Load on the side walls |
|---|---|---|---|---|---|
| Not excavated, base only | 0.63 mm | 0.23 mrad | 0.18 mm | 10 of 25 | none |
| Not excavated, base and sides | 0.27 mm | 0.09 mrad | 0.002 mm | 3 of 25 | 68 % |
| Excavated, base only | 0.86 mm | 0.32 mrad | 0.27 mm | 10 of 25 | none |
| Excavated, base and sides | 0.33 mm | 0.11 mrad | 0.006 mm | 5 of 25 | 70 % |

- **Side contact carries most of the load.** With the sides in contact, the
  wall that the block pushes against carries about 70 % of the lateral load
  through normal pressure; the base and the two other walls carry the rest by
  friction. The top slides and tilts 2.3 to 2.9 times less, and the heel
  barely lifts. The side walls also carry 13 kN of the block's weight by
  friction.
- **Without side contact, the heel lifts.** The base alone resists the
  overturning moment, and two of the five rows of base contacts open at the
  trailing edge. Nothing stops the block's front face, which moves into the
  soil in front of it, as the movie shows.
- **Keeping the pit soil stiffens the response.** The soil around the base is
  then continuous, with no pit, and the block slides and tilts 17 to 30 % less
  than in the excavated mesh, where the soil around the block has its true
  shape.

The movie cuts all four models through their middle, at 300 times the
displacements. The gray outline is the undeformed block.

<div class="femora-video">
  <video controls preload="metadata" poster="../../assets/examples/embedded-block-contact/preview.png">
    <source src="../../assets/examples/embedded-block-contact/block-contact-cases.mp4" type="video/mp4">
    Your browser does not support embedded MP4 video.
  </video>
</div>

??? example "Run the same model with OpenSees"
    Three changes run the same model with OpenSees. The OpenSees executable
    must include `EmbeddedNodeContact`. OpenSees solves the gravity stage
    implicitly, and its default procedure for the lateral stage is implicit
    too (Newmark with Newton); on this mesh a run takes a few hours.

    In step 3, give every contact face IMPL-EX, which implicit analyses need:

    ```python
    contact=True, Kn=1.0e8, Kt=1.0e8, mu=0.5, int_type=1,
    ```

    In step 5, give the dynamic stage a time step and write the Tcl model in
    place of the run:

    ```python
    model.process.add_step(
        model.analysis.dynamic(final_time=LATERAL_DURATION, dt=1.0e-3), "Rock the block"
    )
    ```

    ```python
    # In place of: results = model.run(output_dir=OUTPUT)
    model.export_to_tcl("embedded_block_contact.tcl")
    ```

    Run OpenSees with VTKHDF support in the same directory:

    ```bash
    OpenSees embedded_block_contact.tcl
    ```

??? example "Complete model source"
    ```python
    --8<-- "examples/soil_structure_interaction/embedded_block_contact.py"
    ```

??? example "Complete post-processing source"
    ```python
    --8<-- "examples/soil_structure_interaction/embedded_block_contact_postprocess.py"
    ```
