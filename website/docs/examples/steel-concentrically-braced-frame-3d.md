---
title: "Steel Braced Frame: From Model to Response"
icon: material/file-document-outline
---

# Steel Braced Frame: From Model to Response

Build a five-story steel frame, then follow its response to the Kobe
earthquake or a lateral pushover. Both analyses start from the same
fixed-base building under gravity.

## Meet the Building

Rotate the frame to see its columns, floor beams, and perimeter X-braces.
Three 8 m bays in each direction give a 24 m by 24 m plan. Five stories
give a total height of 18 m.

<iframe src="../../assets/viewer/viewer.html?scene=../scenes/steel-braced-frame.js&amp;variant=default&amp;fallback=../examples/steel-braced-frame/default.png" title="Five-story steel braced frame" loading="lazy" style="width:100%;height:clamp(360px,65vw,680px);border:0"></iframe>

The dashed outlines identify the floors; they are not slab elements.
Each floor has a concentrated mass at its center. A rigid diaphragm will connect
that mass node to the floor joints, allowing the floor to move horizontally
and twist as one plane.

The braces carry axial force. Beams and columns use force-based beam-column
elements. With nonlinear materials, the steel can yield; brace buckling is
not included in this example.

## Define the Building

Run the example from the repository root or follow the tabs in order
in one Python session.

```bash
python examples/buildings/steel_concentrically_braced_frame_3d.py
```

=== "1. Geometry"

    Use metres, kN, tonnes and seconds. Give each story a height and a floor
    mass. The member masses are calculated separately from the steel density
    and section geometry.

    ```python
    --8<-- "examples/buildings/steel_concentrically_braced_frame_3d.py:geometry"
    ```

=== "2. Sections"

    Choose AISC shapes for the columns, beams and braces. Femora looks up
    the section geometry and torsional constant `J`.

    ```python
    --8<-- "examples/buildings/steel_concentrically_braced_frame_3d.py:sections"
    ```

    Each beam spans one bay and each column element spans one story.
    The force-based elements sample five fiber sections along their length.
    Each brace is a single truss element with an axial section.

    Change `column_sections`, `beam_sections`, or `brace_sections` to choose
    other sizes. For more options, see the
    [AISC section tools](../reference/tools/sections/aisc.md) and the
    [building API reference](../reference/tools/buildings/SteelConcentricallyBracedFrame3D/index.md).

=== "3. Materials"

    Use Steel01 with a yield strength of 150 MPa and 1% post-yield hardening.
    Set `nonlinear=False` to use elastic steel with the same fiber sections.

    ```python
    --8<-- "examples/buildings/steel_concentrically_braced_frame_3d.py:materials"
    ```

    The material governs the response of the fibers and braces. The shear
    modulus `G` determines elastic torsion through `GJ`. Femora uses the
    section areas, inertias and density for member mass and rotational inertia.

=== "4. Assembly"

    Build the frame and merge the coincident member ends at each joint.
    This example uses one partition.

    ```python
    --8<-- "examples/buildings/steel_concentrically_braced_frame_3d.py:assembly"
    ```

=== "5. Constraints"

    Fix the base joints and connect each floor to its center of mass.
    Apply these constraints after assembly so Femora can identify the
    joints and mass nodes in the completed mesh.

    ```python
    --8<-- "examples/buildings/steel_concentrically_braced_frame_3d.py:constraints"
    ```

    The diaphragm ties the in-plane motion of each floor. Its joints can
    still move vertically and rotate in bending. The floor mass nodes also
    belong to `building.region` for mass-proportional damping.

## Explore How It Vibrates

Select a mode, animate it, and rotate the view. Look for horizontal sway
and twisting. The deformation is enlarged so the pattern is easy to see.

<iframe src="../../assets/viewer/viewer.html?scene=../scenes/steel-braced-frame.js&amp;variant=default&amp;modes=1&amp;fallback=../examples/steel-braced-frame/mode-1.png" aria-label="Calculated mode shapes of the five-story frame" loading="lazy" style="width:100%;height:clamp(400px,70vw,740px);border:0"></iframe>

After fixing the base and tying each floor to its mass node, calculate the
first six modes of the unloaded building.

```python
modes = building.get_modes(num_modes=6)
print(modes.frequencies)
print(modes.periods)
```

The first mode has a frequency of **1.76 Hz** and a period of **0.57 s**.
The first two modes sway in perpendicular directions. Their periods are
close because the floor plan and bracing are nearly symmetric. Select
mode 3 to see the floors twist.

Use `modes.plot()` to view the shapes locally. This calculation uses the
initial stiffness and supports up to 2,000 independent equations.

## Define the Analysis

Choose the lateral load in step 2. Both cases start from the same gravity equilibrium.

=== "1. Gravity"

    Distribute the floor weights over the joints. Supply `g` as a positive
    magnitude. Femora applies the loads downward. Member self-weight is
    excluded from this pattern.

    ```python
    --8<-- "examples/buildings/steel_concentrically_braced_frame_3d.py:gravity"
    ```

    The gravity stage brings the frame to equilibrium, holds the loads
    constant and resets the clock for lateral loading.

=== "2. Loading"

    Choose one load case. The example runs the earthquake by default.

    === "Earthquake"

        Read the Kobe record from the repository root, convert acceleration
        from g to m/s² and excite the frame along the global X axis.

        ```python
        analysis_type = "earthquake"
        motion_folder = Path("examples/inputs/motions")
        --8<-- "examples/buildings/steel_concentrically_braced_frame_3d.py:earthquake-load"
        ```

    === "Pushover"

        Apply a total lateral force of 5,000 kN. Each floor receives a
        share proportional to its mass times its height above the base.

        ```python
        analysis_type = "pushover"
        --8<-- "examples/buildings/steel_concentrically_braced_frame_3d.py:pushover-load"
        ```

=== "3. Damping"

    For the earthquake, target 2% mass-proportional damping at the
    first elastic frequency. Assigning it to the building region includes
    the concentrated floor masses.

    ```python
    --8<-- "examples/buildings/steel_concentrically_braced_frame_3d.py:damping"
    ```

    The static pushover skips this step.

=== "4. Recorders"

    One building recorder captures displacement, velocity, acceleration
    and global and local member-end forces. The earthquake records relative
    acceleration at 0.01 s intervals. The pushover records each load step.

    ```python
    --8<-- "examples/buildings/steel_concentrically_braced_frame_3d.py:recorder"
    ```

=== "5. Analysis"

    Use implicit time integration for the earthquake. The 42.01 s duration
    includes free vibration after the ground motion ends.

    ```python
    --8<-- "examples/buildings/steel_concentrically_braced_frame_3d.py:analysis"
    ```

    For the pushover, dynamic relaxation brings the structure to
    equilibrium at each of 60 force increments. The horizontal axis of the
    recorded history is the load factor, which reaches 1 at full load.

=== "6. Process and Run"

    Put the steps in execution order. Start the recorder after gravity so the
    results cover the lateral response.

    ```python
    --8<-- "examples/buildings/steel_concentrically_braced_frame_3d.py:process"
    ```

    ```python
    --8<-- "examples/buildings/steel_concentrically_braced_frame_3d.py:run"
    ```

    Keep `results` to read the response in this session. The complete script also prints the run folder.

## Results

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js?v=2"></script>

=== "Earthquake"

    The nonlinear frame reaches a peak roof displacement of **73.87 mm**
    at 12.01 s. The largest story drift is **0.579%** in the first story.

    <femora-plot src="../../assets/examples/steel-braced-frame/response.json" name="roof" decimals="2" series="Femora" size="wide" height="275">Roof displacement over the Kobe record and free vibration.</femora-plot>

    ### Compare Elastic and Nonlinear Response

    Run once with `nonlinear=False` and once with `nonlinear=True`.
    The same geometry, masses, input motion, and damping coefficient
    are used in both cases. The nonlinear frame uses 150 MPa steel.

    <femora-plot src="../../assets/examples/steel-braced-frame/comparisons.json?v=2" name="acceleration" decimals="2" size="wide" height="245">Absolute roof acceleration.</femora-plot>

    <femora-plot src="../../assets/examples/steel-braced-frame/comparisons.json?v=2" name="story" decimals="2" size="wide" height="245">Drift in the story with the largest peak drift.</femora-plot>

    <femora-plot src="../../assets/examples/steel-braced-frame/comparisons.json?v=2" name="base" decimals="2" size="wide" height="245">Base shear.</femora-plot>

    The nonlinear frame develops lower peak acceleration and base shear,
    while retaining permanent deformation. Its final roof displacement
    is approximately **21.2 mm**, compared with **0.08 mm** for the elastic
    frame.

    The drift plot shows the story with the largest peak drift in each model,
    story 2 for the elastic frame and story 1 for the nonlinear frame.
    Yielding changes how the deformation is distributed between stories.

=== "Pushover"

    At **5.00 MN**, the nonlinear frame reaches **137.3 mm** of roof displacement.

    <femora-plot src="../../assets/examples/steel-braced-frame/response.json" name="pushover" decimals="2" series="Femora" size="wide" height="275">Load-controlled pushover of the 150 MPa steel frame.</femora-plot>

    ### Watch the Response

    The viewer shows the OpenSees displacement-controlled run. Move the
    slider to follow the same frame beyond the 5 MN load target.
    The viewer enlarges the movement. The displayed roof displacement
    and base shear are the calculated values.

    <iframe src="../../assets/viewer/viewer.html?scene=../scenes/steel-braced-frame.js&amp;variant=default&amp;response=pushover&amp;fallback=../examples/steel-braced-frame/default-pushover.png" title="Nonlinear pushover of the 150 MPa five-story frame" loading="lazy" style="width:100%;height:clamp(400px,70vw,740px);border:0"></iframe>


    Initially, force increases almost proportionally to displacement.
    As the steel yields, the curve bends and the tangent stiffness falls.
    At 180 mm roof displacement, this 150 MPa frame carries approximately
    **5.20 MN** of base shear.

    ### Compare the Control Methods

    The following comparison uses the stronger **345 MPa** frame.
    Set `yield_strength=345000`, `push_steps=100`, and
    `target_base_shear=11000`. For the displacement-controlled curve,
    use the OpenSees instructions below with a 1% roof drift target.

    <femora-plot src="../../assets/examples/steel-braced-frame/comparisons.json?v=2" name="control" decimals="2" size="wide" height="245">Load and displacement control for the 345 MPa frame.</femora-plot>

    Both methods follow almost the same force-displacement curve.
    Displacement control reaches **180 mm at 10.98 MN**. Load control
    reaches **11.00 MN at 181.8 mm**. Their analysis steps differ because
    one prescribes movement and the other prescribes force.

    Displacement control is a useful starting point when you want to
    follow the building beyond its initial elastic response.

=== "Read Results"

    Open the building recorder to work with floors and members directly.
    The recorder carries the building information needed to identify them.

    ```python
    --8<-- "examples/buildings/steel_concentrically_braced_frame_3d.py:read-results"
    ```

    For a single building recorder, `with building.get_results(results) as response:`
    opens the same data. Use `results[recorder].open(raw=True)` to inspect the
    mesh and fields directly.

    The methods return DataFrames. `floor_displacement()` gives the motion of
    each floor. `interstory_drift()` divides the relative movement between
    floors by story height. `base_shear()` sums member-end forces across the
    base cut, including the braces. For forces in individual members, call
    `response.member_forces(kind="brace")` inside the same block.

=== "Export and Visualize"

    Set `plot_response=True` at the end of the example to display and save
    a figure. Set `save_csv=True` to save histories and a peak summary under
    `processed/`. You can also export tables from a completed run.

    ```python
    folder = results.output_dir / "processed"
    fields = ["floor_displacement", "interstory_drift", "base_shear"]
    with results[recorder].open() as response:
        response.export_csv(folder, responses=fields)
        summary = response.summary(responses=fields)
        summary.to_csv(folder / "summary.csv", index=False)
    ```

    For the earthquake plot, the script adds ground acceleration once to
    the relative floor acceleration. It uses zero ground acceleration
    during the free-vibration tail.

??? example "Run this model with OpenSees"
    To compare the initial modes, set `FEMORA_OPENSEES` to the OpenSees
    executable and call `building.get_modes(num_modes=6, backend="opensees")`
    after applying the constraints.

    Follow the steps through `model.process.add_step(response, analysis_type)`.
    Replace `model.run()` and the subsequent results code with this export.

    ```python
    model.export_to_tcl("frame.tcl")
    building.export_metadata(model, "building.structure.h5", units=units)
    ```

    Run the exported model in the same folder.

    ```bash
    OpenSees frame.tcl
    ```

    Read the recorded response with the saved building index.

    ```python
    from femora.results import BuildingResults

    with BuildingResults.open("response*.vtkhdf", metadata="building.structure.h5") as response:
        drift = response.interstory_drift("x")
        shear = response.base_shear("x")
    ```

<details class="example" id="comparison" markdown="1">
<summary>Compare Femora and OpenSees</summary>

Both runs use the 150 MPa steel frame with damping applied to the floor
masses during the earthquake. The solid and dashed curves nearly coincide.
The comparison uses all 4,201 earthquake samples and all 60 load steps.
The time plots keep the high and low values in short windows.

=== "Roof displacement"

    <femora-plot src="../../assets/examples/steel-braced-frame/response.json" name="roof" decimals="2" size="wide" height="275">Roof displacement for Femora and OpenSees.</femora-plot>

=== "First-story drift"

    <femora-plot src="../../assets/examples/steel-braced-frame/response.json" name="drift" decimals="2" size="wide" height="275">First-story drift for Femora and OpenSees.</femora-plot>

=== "Base shear"

    <femora-plot src="../../assets/examples/steel-braced-frame/response.json" name="shear" decimals="2" size="wide" height="275">Base shear for Femora and OpenSees.</femora-plot>

=== "Load-controlled pushover"

    <femora-plot src="../../assets/examples/steel-braced-frame/response.json" name="pushover" decimals="2" size="wide" height="275">Load-controlled pushover for Femora and OpenSees.</femora-plot>

</details>

<script defer src="../../javascripts/comparison.js"></script>

??? example "Run a displacement-controlled pushover with OpenSees"
    To follow the frame to 1% roof drift, select the pushover load case.
    Replace the analysis in step 5 with the following definition, then
    add the process steps and use the OpenSees export above.

    ```python
    roof_node = lateral.get_loads()[-1].node_mask.to_tags()[0]
    response = model.analysis.static(
        name="pushover",
        constraint_handler=model.analysis.constraint.transformation(),
        numberer=model.analysis.numberer.rcm(),
        system=model.analysis.system.umfpack(),
        algorithm=model.analysis.algorithm.newton(),
        test=model.analysis.test.energyincr(tol=1e-8, max_iter=30),
        integrator=model.analysis.integrator.displacementcontrol(
            node_tag=roof_node, dof=1, incr=0.01 * building.total_height / push_steps,
        ),
        num_steps=push_steps, max_retries=0,
    )
    ```

??? example "Reopen saved results"
    In a new Python session, load the run folder printed by the script.
    Move the entire folder together to keep the recorder files and building
    index together.

    ```python
    from femora.results import load

    results = load("path/to/run")
    with results["response"].open() as response:
        drift = response.interstory_drift("x")
        shear = response.base_shear("x")
    ```

??? example "Complete code"
    Save the script in `examples/buildings/` so it can find the Kobe record
    in `examples/inputs/motions/`. Set `analysis_type = "pushover"` to run
    the lateral load case instead.

    ```python
    --8<-- "examples/buildings/steel_concentrically_braced_frame_3d.py"
    ```

### Try it yourself

Change one setting at a time and compare the response with the original frame.

- Raise `yield_strength` to `345000` kPa. How much roof displacement remains after the earthquake?
- For the pushover, set `x_bays=[6, 6, 6]`. How far does the roof move under the same 5 MN load?
- Try `brace_pattern="single_diagonal"` in `geometry`. Which story has the largest drift?

The earthquake analysis recalculates the first frequency for each frame
and uses it to set the damping coefficient.
