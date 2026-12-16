---
title: Partitioned Layered Soil Domain
icon: material/file-document-outline
---

# Partitioned Layered Soil Domain

What happens to the surface motion when we widen the
[layered soil column](layered-elastic-soil-column.md) to 10 m × 10 m?
Keep the same 18 m soil profile and shake the base horizontally.
With uniform layers and laminar side boundaries, the motion should
remain nearly uniform across the surface.

The mesh has 2,500 bricks and 3,146 nodes. Start with a local run.
See [Parallel execution](#parallel-execution) to use multiple threads or processes.

<div class="femora-embed">
  <iframe src="../../assets/viewer/viewer.html?scene=../scenes/soil-domain.js"
          aria-label="Three soils in the layered domain" loading="lazy"></iframe>
</div>

Select a soil in the legend to highlight its layers in the mesh.

## Build the model

=== "1. Soil profile"

    Define the five mesh parts from the bottom up. The bottom three
    parts represent the same dense Ottawa sand with different element heights.

    ```python
    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:imports"

    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:configuration"
    ```

=== "2. Mesh"

    Create a 10 × 10 grid of standard bricks at each elevation.
    Set `lumped=True` to place the element mass at the nodes for explicit
    time integration. Apply the same Rayleigh damping to all five parts.

    ```python
    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:model-and-mesh"
    ```

=== "3. Assembly and constraints"

    Join the layers in one section. Tie boundary nodes at the same
    elevation together and fix the base.

    ```python
    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:section"

    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:constraints"
    ```

=== "4. Loading"

    Apply the acceleration from the frequency sweep along the $x$ axis.
    The motion files are in `examples/inputs/motions`.

    ```python
    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:loading"
    ```

=== "5. Recorder"

    Save the response at the first solver step at least 0.01 s after
    the previous record. For a larger model, use the recorder’s
    `nodes` argument to save only the stations you need.

    ```python
    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:recorder"
    ```

=== "6. Analysis and run"

    Let the soil settle under gravity before applying the sweep. Femora
    computes a stable time step for the explicit analysis. The recorder
    interval controls how often you save results.

    ```python
    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:analysis"

    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:run"
    ```

## Results

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js"></script>

=== "Surface motion"

    Compare the center of the surface with the corner at $(5, 5, 0)$ m.
    The plot shows the motion near the largest pulse. The curves overlap.
    Across the full 40 s, the relative accelerations differ by less than
    $3.2 \times 10^{-5}$ m/s².

    <femora-plot src="../../assets/examples/partitioned-layered-soil-domain/results.json" name="surface" size="wide" decimals="2" height="250">Relative acceleration at the center and corner.</femora-plot>

=== "Amplification"

    Add the base acceleration to the relative surface acceleration, then
    divide the amplitude of the surface spectrum by the amplitude of the
    base spectrum. Compare the peaks with the one-dimensional solution for
    the same three soils.

    The first peak is the strongest. Femora gives an amplification of
    **26.74 at 3.524 Hz**. The analytical solution gives **26.21 at 3.55 Hz**.

    <femora-plot src="../../assets/examples/partitioned-layered-soil-domain/results.json" name="transfer" size="standard" decimals="2">Surface amplification from Femora and the analytical solution.</femora-plot>

    ??? example "Calculate the amplification"
        ```python
        --8<-- "examples/site_response/partitioned_layered_soil_domain.py:transfer"
        ```

=== "Deformed response"

    Watch how the soil moves across the width of the domain as the wave
    travels upward.

    <div class="femora-video">
      <video controls preload="metadata">
        <source src="../../assets/examples/partitioned-layered-soil-domain/response.mp4" type="video/mp4">
        Your browser does not support embedded MP4 video.
      </video>
    </div>

    Displacements are magnified 15 times. The colors identify the three soils.

    ??? example "Create the movie"
        ```python
        --8<-- "examples/site_response/partitioned_layered_soil_domain.py:movie"
        ```

## Parallel execution

=== "CPU threads"

    On a single computer, check which solver Femora will use.

    ```python
    import femora as fm

    fm.info()
    ```

    If the report shows OpenMP, replace the run line in step 6 to use
    four threads. They share one mesh and write one recorder file.

    ```python
    results = model.run(threads=4)
    ```

    Leave out `threads` to use the solver's default. Try changing only
    the thread count and comparing `results.elapsed_time` and the peak
    surface acceleration.

=== "Distributed computing"

    With an MPI-enabled FemoraX build, keep the assembly unchanged.
    Replace the run and results code in step 6 with the model export.

    ```python
    model.export("soil.femorax.h5")
    ```

    Launch eight processes from the folder containing the exported model.

    ```bash
    mpiexec -n 8 femorax run soil.femorax.h5 --distributed
    ```

    FemoraX partitions the domain during setup. Each process reads its
    portion. You can change the process count without exporting again.

??? example "Run the same model with OpenSeesMP"
    **1. Partition the mesh**

    OpenSeesMP needs the partition assignments in the Tcl model. Replace
    the `create_section` call in step 3 with the following code before
    assembling the mesh.

    ```python
    ranks = 8
    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:metis"
    ```

    Each color shows one of the eight METIS partitions. Rotate the domain
    to see how the partitions extend through the soil layers.

    <div class="femora-embed">
      <iframe src="../../assets/viewer/viewer.html?scene=../scenes/soil-domain.js&amp;metis=1"
              aria-label="Eight METIS partitions for OpenSeesMP" loading="lazy"></iframe>
    </div>

    **2. Choose the gravity and dynamic analyses**

    With the stages from step 6, Femora exports static gravity in ten load
    increments and a transient Newmark analysis for the sweep. It selects
    ParallelRCM and Mumps for the partitioned mesh.

    To use the original transient procedure for both stages instead, replace
    the `gravity` and `dynamic` definitions in step 6 with the code below.
    Pass each analysis to its stage through `opensees`. Keep the four
    `model.process.add_step(...)` calls in their original order.

    ```python
    settings = dict(
        constraint_handler=model.analysis.constraint.transformation(),
        numberer=model.analysis.numberer.parallelrcm(),
        system=model.analysis.system.mumps(),
        algorithm=model.analysis.algorithm.linear(),
        test=model.analysis.test.normunbalance(tol=1e-8, max_iter=10),
        integrator=model.analysis.integrator.newmark(gamma=0.6, beta=0.3025),
    )

    gravity_analysis = model.analysis.transient(
        name="gravity", dt=1.0, num_steps=30, **settings
    )
    sweep_analysis = model.analysis.transient(
        name="frequency_sweep", dt=0.001, final_time=DYNAMIC_FINAL_TIME, **settings
    )

    reset_time = model.actions.set_time(0.0)
    gravity = model.analysis.gravity(opensees=[gravity_analysis, reset_time])
    dynamic = model.analysis.dynamic(
        final_time=DYNAMIC_FINAL_TIME, opensees=[sweep_analysis]
    )
    ```

    The gravity analysis runs for 30 steps. Resetting the clock starts
    the base motion at zero. The sweep then runs with a 0.001 s time step.

    **3. Export and run**

    Replace `results = model.run()` and the results code with the Tcl export.

    ```python
    model.export_to_tcl("soil.tcl")
    ```

    Launch one process per partition.

    ```bash
    mpiexec -n 8 OpenSeesMP soil.tcl
    ```

    To read the surface response across the output files, open them as one set.

    ```python
    import femora as fm

    with fm.results.open("partitioned_site_response*.vtkhdf") as response:
        surface = response.nearest_point((0, 0, 0), tolerance=1e-6)
        acceleration = response.point_history("acceleration", surface, component="x")
    ```



??? example "View the complete Python script"
    ```python
    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:imports"

    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:configuration"

    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:model-and-mesh"

    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:section"

    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:constraints"

    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:loading"

    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:recorder"

    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:analysis"

    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:run"

    --8<-- "examples/site_response/partitioned_layered_soil_domain.py:transfer"
    ```

**Try it yourself.** Change the horizontal element size to 0.5 m.
How many bricks are in each horizontal layer now?
