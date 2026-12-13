---
title: Laterally Loaded Pile
icon: material/file-document-outline
---

# Laterally Loaded Pile

How far does a pile head move under a horizontal load of 1 MN, and where
does the pile bend most? Model a 1 m diameter pile embedded 10 m in elastic
soil, with its head 1 m above ground.

## Soil and pile

<div class="femora-embed">
  <iframe
    src="../../assets/viewer/viewer.html?scene=../scenes/laterally-loaded-pile.js"
    aria-label="Interactive laterally loaded pile interface"
    loading="lazy"
  ></iframe>
</div>

The blue cylinder shows the pile at its actual diameter. The orange cells
are the soil bricks selected by the interface. Lower the soil opacity and
choose **Beam axis** to see the 21 pile nodes.

## Build the model

Run the tabs in order in one Python session, or run the complete example
from the Femora repository root.

```bash
python examples/soil_structure_interaction/laterally_loaded_pile.py
```

=== "1. Soil"

    Divide the 16 m × 16 m × 10 m soil block into four quadrants. Grade the mesh toward the pile in both horizontal directions. Use 25 uniform layers, each 0.40 m thick. The full mesh has 16 × 16 × 25 cells (6,400 bricks). The soil has an elastic modulus of 200 MPa.

    ```python
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:configuration"
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:soil-domain"
    ```

=== "2. Pile"

    Build 20 beam elements from the tip to the head. The circular section has an elastic modulus of 10 GPa. Multiply density by area to obtain the mass per metre.

    ```python
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:pile"
    ```

=== "3. Interface"

    Assemble the soil and pile separately. Soil nodes have three translations, while pile nodes also have three rotations. The interface couples the pile surface to the soil using eight points around the circumference and four along each element. Fix translations at the sides and base of the soil block.

    ```python
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:interface-and-assembly"
    ```

=== "4. Loading"

    Select the single node at the pile head. The first load component acts along the global x axis. A linear time series brings the load to 1 MN in one second.

    ```python
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:loading"
    ```

=== "5. Recorders"

    Use one VTKHDF recorder for nodal displacements and member forces. Request a frame every 0.025 s to capture the motion during loading.

    ```python
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:record"
    ```

=== "6. Steps and analysis"

    To find the static response, increase the load gradually, then hold it with `load_const()`. Mass-proportional damping removes the remaining motion. The second stage ends at 3 s, two seconds after the ramp ends.

    ```python
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:analysis"

    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:steps"
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:run"
    ```

## Results

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js"></script>

### Displacement, shear and bending moment along the pile

Read the profiles from the tip at −10 m to the head at +1 m.
The horizontal line at zero elevation marks the ground surface.

<div class="profile-pair pile-profiles">
  <femora-plot src="../../assets/examples/laterally-loaded-pile/results.json" name="displacement" height="380">Lateral displacement at all 21 pile nodes.</femora-plot>
  <femora-plot src="../../assets/examples/laterally-loaded-pile/results.json" name="shear" height="380">Signed shear force at the lower end of each beam.</femora-plot>
  <femora-plot src="../../assets/examples/laterally-loaded-pile/results.json" name="moment" height="380">Bending moment magnitude at the lower end of all 20 beams.</femora-plot>
</div>

The head moves **7.28 mm**. The largest recorded bending moment,
**950.8 kN·m**, occurs **0.10 m below ground**. The shear and moment profiles
end at the lower end of the top beam, 0.45 m above ground. At that
section the shear is **−1,000 kN**, balancing the 1 MN head load.

??? example "Watch the pile deform"
    The front half of the soil is hidden to reveal the pile. The animation
    magnifies displacement 120 times. Each frame shows one recorded state.
    Colors show the magnitude of soil displacement in millimetres. The scale
    stays fixed so you can follow the spread of movement. Dark red groups
    values above 0.6 mm to make smaller movements farther from the pile visible.
    The caption gives the actual horizontal displacement of the pile head.

    <div class="femora-video">
      <video controls preload="none" aria-label="Pile and surrounding soil under lateral loading">
        <source src="../../assets/examples/laterally-loaded-pile/pile-motion.mp4" type="video/mp4">
      </video>
    </div>

=== "1. Displacement profile"

    Select the pile nodes and order them by elevation. Read the horizontal
    displacement from the last recorded frame.

    ```python
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:displacement"
    ```

=== "2. Shear and moment profiles"

    Each beam starts at its lower end. Read the force along the global x axis
    (component 0 of `force3D`) and the moment about the global y axis
    (component 4). Keep the sign of the shear and plot the magnitude of the moment.

    ```python
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:moment"
    ```

=== "3. Plot all three profiles"

    ```python
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:plot"
    ```

=== "4. Create a movie"

    Set `make_movie = True` to save `pile-motion.mp4` in the run folder.
    PyVista draws the pile at its model diameter and updates the mesh
    from the recorded nodal displacements. Change `scale` to adjust the
    deformation or `soil_opacity` to see more of the pile.

    ```python
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:movie"
    ```

??? example "Run the same model with OpenSees"
    Start a fresh session and run steps 1–5. Replace step 6 with the
    following static analysis. OpenSees applies the full load in one
    step.

    ```python
    --8<-- "examples/verification/laterally_loaded_pile.py:static"

    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:steps"
    model.process.add_step(static, "Apply the full head load")
    model.export_to_tcl("pile.tcl")
    ```

    Run the exported file in the same directory with an OpenSees build
    that supports the embedded beam interface and VTKHDF.

    ```bash
    OpenSees pile.tcl
    ```

<details class="example" id="comparison" markdown="1">
<summary>Compare Femora and OpenSees</summary>

Femora ties the pile to the soil directly. OpenSees uses a penalty to
resist relative motion at the interface. Increase the penalty to see
where the two displacement and moment profiles converge.

The solid line shows Femora and the dashed line shows OpenSees. Both
profiles use the same elevations. The moment plots show magnitudes.

=== "10¹² (default)"

    <div class="profile-pair">
      <femora-plot src="../../assets/examples/laterally-loaded-pile/comparison.json" name="ux-12" height="380">Lateral displacement along the pile for Femora and OpenSees at penalty 10¹² (default).</femora-plot>
      <femora-plot src="../../assets/examples/laterally-loaded-pile/comparison.json" name="moment-12" height="380">Bending moment magnitude along the pile for Femora and OpenSees at penalty 10¹² (default).</femora-plot>
    </div>

    At the head, OpenSees gives **7.354 mm** and Femora gives **7.279 mm**. The largest difference in bending moment occurs 0.65 m below ground.

=== "10¹⁴"

    <div class="profile-pair">
      <femora-plot src="../../assets/examples/laterally-loaded-pile/comparison.json" name="ux-14" height="380">Lateral displacement along the pile for Femora and OpenSees at penalty 10¹⁴.</femora-plot>
      <femora-plot src="../../assets/examples/laterally-loaded-pile/comparison.json" name="moment-14" height="380">Bending moment magnitude along the pile for Femora and OpenSees at penalty 10¹⁴.</femora-plot>
    </div>

    The displacement curves nearly overlap. The head moves **7.286 mm** in OpenSees and **7.279 mm** in Femora, a difference of **0.095%**.

=== "10¹⁰"

    <div class="profile-pair">
      <femora-plot src="../../assets/examples/laterally-loaded-pile/comparison.json" name="ux-10" height="380">Lateral displacement along the pile for Femora and OpenSees at penalty 10¹⁰.</femora-plot>
      <femora-plot src="../../assets/examples/laterally-loaded-pile/comparison.json" name="moment-10" height="380">Bending moment magnitude along the pile for Femora and OpenSees at penalty 10¹⁰.</femora-plot>
    </div>

    OpenSees gives **8.097 mm** at the head. Both solvers place the largest recorded moment 0.10 m below ground.

=== "10⁸"

    <div class="profile-pair">
      <femora-plot src="../../assets/examples/laterally-loaded-pile/comparison.json" name="ux-8" height="380">Lateral displacement along the pile for Femora and OpenSees at penalty 10⁸.</femora-plot>
      <femora-plot src="../../assets/examples/laterally-loaded-pile/comparison.json" name="moment-8" height="380">Bending moment magnitude along the pile for Femora and OpenSees at penalty 10⁸.</femora-plot>
    </div>

    The weaker tie allows more relative motion. The OpenSees head displacement reaches **30.765 mm**, and the peak moment shifts to 1.20 m below ground. The horizontal axes expand to fit this response.

</details>

<script defer src="../../javascripts/comparison.js"></script>

??? example "View the complete Python script"
    ```python
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:configuration"
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:soil-domain"
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:pile"
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:interface-and-assembly"
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:loading"
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:record"
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:analysis"

    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:steps"
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:run"
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:displacement"
    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:moment"

    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:plot"

    --8<-- "examples/soil_structure_interaction/laterally_loaded_pile.py:movie"
    ```
