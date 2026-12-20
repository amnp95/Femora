---
title: Elastic and Plastic Basin
icon: material/file-document-outline
---

# Elastic and Plastic Basin

How does a soft soil basin change earthquake motion at the ground surface?
This example compares an elastic basin, a plastic basin, and a layered
background without a basin at three sites. It walks through model construction,
DRM excitation, and surface-response interpretation. Femora runs the nine cases
on one computer.

Within each site, the three configurations share the same geometry, mesh,
incoming wave field, and recording settings. The no-basin configuration assigns
the host layer's material, density, and damping to the basin cells. Comparing
against this background isolates the effect of the soft inclusion.

## Regional Background

The incoming motions come from a physics-based **SW4 regional earthquake
simulation**, described by [Huang and McCallen (2025)](https://doi.org/10.1002/eqe.4350).
The scenario represents a magnitude Mw 6.5 strike-slip earthquake. SW4 computes
wave propagation from the fault through the regional geology, including a
sedimentary basin. Three DRM boxes extract the wave field at different sites.

=== "3D View"

    <iframe src="../../assets/viewer/viewer.html?scene=../scenes/basin-regional.js&amp;fallback=../examples/basin/regional_3d.png" title="Interactive regional basin, fault plane, and DRM sites" loading="lazy" style="width:100%;height:clamp(340px,65vw,720px);border:0;border-radius:6px"></iframe>

    [View static figure](../assets/examples/basin/regional_3d.png)

=== "Site Plan"

    <div class="femora-boundary-schematic">
    --8<-- "website/docs/assets/examples/basin/regional_sites.svg"
    </div>

| Site | Approximate Fault-Normal Distance | Position Relative to Site 1 |
|---|---|---|
| 1 | 1 km | Near-fault reference site |
| 2 | 1 km | 20 km along the fault |
| 3 | 18 km | 17 km farther from the fault |

DRM transfers the regional wave field into each local Femora model. The
**regional sedimentary basin in SW4** and the **small local soft basin added
in Femora** are distinct. The no-basin case omits only the additional local
basin; its excitation still contains the regional source, propagation, and
site effects. The following model focuses on how that additional soft deposit
changes the surface motion.

## Model and Assumptions

| Item | Configuration |
|---|---|
| Units | m, kN, tonne, s; moduli and stresses in kPa |
| Physical domain | 128 x 128 x 48 m |
| Mesh | 4 m bricks; 12,288 physical cells; lumped mass |
| Basin | Sphere center (0, 0, 70) m, radius 85 m, intersected with the soil |
| Materials | Elastic host; elastic or PressureIndependMultiYield basin |
| Absorber | Eight layers on the sides and bottom; Rayleigh damping setting 0.95 |
| Analysis | Gravity by dynamic relaxation; explicit shaking at 0.9 of the stable step |
| Time | 27.4 s; recording interval 0.02 s |

<div class="femora-boundary-schematic">
--8<-- "website/docs/assets/examples/basin/model.svg"
</div>

The basin is a **shallow spherical cap** with its ideal bottom at z = -15 m
and surface radius approximately 48.22 m. Whole bricks are assigned by their
cell centers, producing a stepped interface. Shared basin and host nodes are
merged during assembly so that the materials form one continuous soil domain.

=== "3D mesh"

    <div class="femora-embed">
      <iframe src="../../assets/viewer/viewer.html?scene=../scenes/bent-basin-mesh.js&amp;data=../examples/basin/mesh.json"
              title="Interactive local basin mesh with six host layers"
              style="height:460px" loading="lazy"></iframe>
    </div>

    The physical soil mesh opens with a cut at y = 0. Drag the gold center
    to move the plane, its arrow to slide through the mesh, or either colored
    ring to rotate it. **Flip half** switches the retained side; **Reset plane**
    restores the initial cut. Hide the widget for an unobstructed section, or
    disable cutting to see the whole domain. Select a layer to hide it and
    reveal the stepped basin.

=== "Static mesh views"

    ![Basin mesh: perspective cutaway and center section showing the stepped interface](../assets/examples/basin/mesh.png#only-light)
    ![Basin mesh: perspective cutaway and center section showing the stepped interface](../assets/examples/basin/mesh_dark.png#only-dark)

The cutaway and center section show the physical soil mesh. The absorbing
extension is omitted from this view. All cases use small-strain brick elements;
only the plastic basin has nonlinear material behavior.

## Model Construction

=== "1. Define the basin"

    The `material` argument of `build_model()` selects `"elastic"`,
    `"plastic"`, or `"no_basin"`. The workflow builds all three at each site.

    Both basin materials use density 1.8 tonne/m3, Vs = 150 m/s, and
    Vp = 300 m/s. These give shear modulus G = 40,500 kPa and bulk modulus
    K = 108,000 kPa. The plastic material uses cohesion 20 kPa and peak shear
    strain 0.1. The no-basin case retains the same cells but uses their
    corresponding host-layer properties.

    ```python
    --8<-- "examples/domain_reduction_method/basin.py:basin-material"
    ```

=== "2. Build the layers"

    The six host layers extend downward from the surface, each with two rows
    of 4 m bricks. Only the upper two layers intersect the basin. The mesh
    separates basin cells from host cells without duplicating either.

    | Layer | Thickness (m) | Density (tonne/m3) | Vp (m/s) | Vs (m/s) | Damping Ratio |
    |---|---:|---:|---:|---:|---:|
    | 1 | 8 | 2.14205 | 669.05 | 353.10 | 0.0296 |
    | 2 | 8 | 2.14620 | 785.25 | 414.40 | 0.0269 |
    | 3 | 8 | 2.15035 | 886.05 | 467.60 | 0.0249 |
    | 4 | 8 | 2.15445 | 976.40 | 515.30 | 0.0234 |
    | 5 | 8 | 2.15860 | 1059.05 | 558.95 | 0.0221 |
    | 6 | 8 | 2.16275 | 1135.65 | 599.40 | 0.0211 |

    ```python
    --8<-- "examples/domain_reduction_method/basin.py:mesh"
    ```

=== "3. Add the boundary"

    Eight 4 m absorbing rows extend the model 32 m at each side and below.
    The extension uses `rayleigh_damping=0.95` to attenuate outgoing waves,
    separately from the physical-soil damping. The outer side and bottom
    faces are fixed; the top surface remains free.

    ```python
    --8<-- "examples/domain_reduction_method/basin.py:boundary"
    ```

=== "4. Initialize and analyze"

    Host-layer Rayleigh damping uses the ratios in the table, fitted at
    3 and 15 Hz. Both basin variants use 3% viscous damping at those
    frequencies; the plastic material additionally supports hysteretic
    dissipation. Set `NO_PHYSICAL_DAMPING = True` to disable basin and host
    viscous damping while retaining the absorber damping.

    Self-weight is applied through the brick body forces. The gravity stage
    brings the soil to rest under its weight; in the plastic case the basin is
    then switched to its own law and brought to rest again, while elastic
    materials stay elastic. The weight is then held and the clock reset to 0 s.
    Femora reaches each rest state by dynamic relaxation and stops a stage
    that does not reach equilibrium. The shaking runs explicitly at 0.9 of the
    stable step Femora computes. Responses are recorded every 0.02 s. The
    `opensees` lists hold the OpenSees procedure, described at the end of
    the page.

    ```python
    --8<-- "examples/domain_reduction_method/basin.py:analysis"
    ```

## Results

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js"></script>

The following comparisons come from Femora and cover 0-27.4 s at all three
sites, with physical viscous damping enabled. Each history contains 1,369
recorded samples at 0.02 s intervals. The plots show the first 20 s, which
hold every peak; the peak ratios use the whole record. Within each site, the
three models share the same incoming DRM wave field and differ in the material
assigned to the basin cells.

=== "Elastic Basin"

    <femora-plot src="../../assets/examples/basin/center.json" name="site1_x" series="Elastic basin, No basin" legend="only" size="full">Solid: elastic basin. Dashed: no basin.</femora-plot>

    <div class="plot-row plot-titles"><span>Site 1</span><span>Site 2</span><span>Site 3</span></div>
    <div class="plot-row">
      <femora-plot src="../../assets/examples/basin/center.json" name="site1_x" series="Elastic basin, No basin" legend="none" size="full" height="200" decimals="2">X acceleration at the center surface point, Site 1: elastic basin and no basin.</femora-plot>
      <femora-plot src="../../assets/examples/basin/center.json" name="site2_x" series="Elastic basin, No basin" legend="none" size="full" height="200" decimals="2">X acceleration at the center surface point, Site 2: elastic basin and no basin.</femora-plot>
      <femora-plot src="../../assets/examples/basin/center.json" name="site3_x" series="Elastic basin, No basin" legend="none" size="full" height="200" decimals="2">X acceleration at the center surface point, Site 3: elastic basin and no basin.</femora-plot>
      <femora-plot src="../../assets/examples/basin/center.json" name="site1_y" series="Elastic basin, No basin" legend="none" size="full" height="200" decimals="2">Y acceleration at the center surface point, Site 1: elastic basin and no basin.</femora-plot>
      <femora-plot src="../../assets/examples/basin/center.json" name="site2_y" series="Elastic basin, No basin" legend="none" size="full" height="200" decimals="2">Y acceleration at the center surface point, Site 2: elastic basin and no basin.</femora-plot>
      <femora-plot src="../../assets/examples/basin/center.json" name="site3_y" series="Elastic basin, No basin" legend="none" size="full" height="200" decimals="2">Y acceleration at the center surface point, Site 3: elastic basin and no basin.</femora-plot>
      <femora-plot src="../../assets/examples/basin/center.json" name="site1_z" series="Elastic basin, No basin" legend="none" size="full" height="200" decimals="2">Z acceleration at the center surface point, Site 1: elastic basin and no basin.</femora-plot>
      <femora-plot src="../../assets/examples/basin/center.json" name="site2_z" series="Elastic basin, No basin" legend="none" size="full" height="200" decimals="2">Z acceleration at the center surface point, Site 2: elastic basin and no basin.</femora-plot>
      <femora-plot src="../../assets/examples/basin/center.json" name="site3_z" series="Elastic basin, No basin" legend="none" size="full" height="200" decimals="2">Z acceleration at the center surface point, Site 3: elastic basin and no basin.</femora-plot>
    </div>

    Columns are Sites 1-3; rows are the X, Y and Z acceleration at the center
    surface point `(0, 0, 0)`. The solid curve is the soft elastic basin and
    the dashed curve the layered no-basin background.

    The elastic basin increases center peak accelerations in every component.
    Peak ratios range from approximately **2.10 to 4.35**, depending on site
    and direction. Site 2 has the largest absolute center acceleration:
    **29.18 m/s2 in Y**. Site 3 has the largest relative center amplification,
    **4.35 times** its no-basin peak in X; a larger ratio does not necessarily
    mean a larger absolute acceleration.

    The elastic basin intentionally retains its stiffness during strong
    shaking. Without modulus reduction and hysteretic dissipation, it can
    overpredict amplification compared with yielding soil. This idealized
    case illustrates the amplification potential of the soft basin rather
    than realistic strong-motion soil behavior.

=== "Plastic Basin"

    <femora-plot src="../../assets/examples/basin/center.json" name="site1_x" series="Plastic basin, No basin" legend="only" size="full">Solid: plastic basin. Dashed: no basin.</femora-plot>

    <div class="plot-row plot-titles"><span>Site 1</span><span>Site 2</span><span>Site 3</span></div>
    <div class="plot-row">
      <femora-plot src="../../assets/examples/basin/center.json" name="site1_x" series="Plastic basin, No basin" legend="none" size="full" height="200" decimals="2">X acceleration at the center surface point, Site 1: plastic basin and no basin.</femora-plot>
      <femora-plot src="../../assets/examples/basin/center.json" name="site2_x" series="Plastic basin, No basin" legend="none" size="full" height="200" decimals="2">X acceleration at the center surface point, Site 2: plastic basin and no basin.</femora-plot>
      <femora-plot src="../../assets/examples/basin/center.json" name="site3_x" series="Plastic basin, No basin" legend="none" size="full" height="200" decimals="2">X acceleration at the center surface point, Site 3: plastic basin and no basin.</femora-plot>
      <femora-plot src="../../assets/examples/basin/center.json" name="site1_y" series="Plastic basin, No basin" legend="none" size="full" height="200" decimals="2">Y acceleration at the center surface point, Site 1: plastic basin and no basin.</femora-plot>
      <femora-plot src="../../assets/examples/basin/center.json" name="site2_y" series="Plastic basin, No basin" legend="none" size="full" height="200" decimals="2">Y acceleration at the center surface point, Site 2: plastic basin and no basin.</femora-plot>
      <femora-plot src="../../assets/examples/basin/center.json" name="site3_y" series="Plastic basin, No basin" legend="none" size="full" height="200" decimals="2">Y acceleration at the center surface point, Site 3: plastic basin and no basin.</femora-plot>
      <femora-plot src="../../assets/examples/basin/center.json" name="site1_z" series="Plastic basin, No basin" legend="none" size="full" height="200" decimals="2">Z acceleration at the center surface point, Site 1: plastic basin and no basin.</femora-plot>
      <femora-plot src="../../assets/examples/basin/center.json" name="site2_z" series="Plastic basin, No basin" legend="none" size="full" height="200" decimals="2">Z acceleration at the center surface point, Site 2: plastic basin and no basin.</femora-plot>
      <femora-plot src="../../assets/examples/basin/center.json" name="site3_z" series="Plastic basin, No basin" legend="none" size="full" height="200" decimals="2">Z acceleration at the center surface point, Site 3: plastic basin and no basin.</femora-plot>
    </div>

    The solid curve is the plastic basin; the dashed curve is again the
    no-basin background. Each plot uses the **same time and acceleration
    ranges** as its counterpart in the elastic tab, so changing tabs does not
    change the visual scale.

    Plastic-case center peaks are lower than the elastic-case peaks in every
    component at all sites. How much the basin amplifies depends on the
    strength of the shaking. At Sites 1 and 2, where the background peaks
    reach 0.43-0.85 g, the clay yields early and the horizontal center peaks
    fall to approximately **0.46-0.62** of the background. At Site 3, with
    background peaks of 0.25 g and 0.09 g, the basin amplifies the horizontal
    peaks by **1.36** in X and **1.74** in Y. The vertical motion amplifies at
    every site, by approximately **1.53-1.80**. The clay
    (PressureIndependMultiYield) yields in shear only: it limits the shear
    stress passed to the surface, while its bulk response, which carries much
    of the vertical motion, stays elastic.

    Below about 4 m depth the clay is already near its strength when gravity
    is balanced. With Vp = 2 Vs, the horizontal stress at rest is half the
    vertical one, so the shear stress from the clay's own weight grows by
    about 4.5 kPa per meter of depth. A constant cohesion of 20 kPa can carry
    it to a depth of about 4-5 m.

=== "Peak Amplification"

    **Center `(0, 0, 0)`**

    <div class="plot-row">
      <femora-plot src="../../assets/examples/basin/peaks.json" name="center_x" size="full" height="240" decimals="2">X peak ratios at the center probe for the three sites.</femora-plot>
      <femora-plot src="../../assets/examples/basin/peaks.json" name="center_y" size="full" height="240" decimals="2">Y peak ratios at the center probe for the three sites.</femora-plot>
      <femora-plot src="../../assets/examples/basin/peaks.json" name="center_z" size="full" height="240" decimals="2">Z peak ratios at the center probe for the three sites.</femora-plot>
    </div>

    **Near edge `(48, 0, 0)`**

    <div class="plot-row">
      <femora-plot src="../../assets/examples/basin/peaks.json" name="edge_x" size="full" height="240" decimals="2">X peak ratios at the edge probe for the three sites.</femora-plot>
      <femora-plot src="../../assets/examples/basin/peaks.json" name="edge_y" size="full" height="240" decimals="2">Y peak ratios at the edge probe for the three sites.</femora-plot>
      <femora-plot src="../../assets/examples/basin/peaks.json" name="edge_z" size="full" height="240" decimals="2">Z peak ratios at the edge probe for the three sites.</femora-plot>
    </div>

    Rows show the center and near-edge surface probes; columns show the X,
    Y and Z components. Blue bars represent the elastic basin and orange
    bars the plastic basin. Each bar is computed at the same site,
    component, and probe as:

    $$
    R_{\mathrm{PGA}} =
    \frac{\max_t |a_{\mathrm{basin}}(t)|}
         {\max_t |a_{\mathrm{no\ basin}}(t)|}.
    $$

    The dashed line at **1** denotes an unchanged peak.

    | Site | Elastic Center X / Y / Z | Plastic Center X / Y / Z |
    |---|---|---|
    | 1 | 2.10 / 2.12 / 2.64 | 0.46 / 0.58 / 1.53 |
    | 2 | 2.61 / 4.20 / 3.02 | 0.62 / 0.57 / 1.80 |
    | 3 | 4.35 / 3.51 / 3.11 | 1.36 / 1.74 / 1.74 |

    The strongest peak changes occur at the center. Near-edge ratios range
    approximately **0.93-1.13**. This shows spatial variation in the basin
    effect: center peaks change substantially more than those near the edge.

    The 4 m bricks carry waves up to about 4.7 Hz in the basin (Vs = 150 m/s,
    eight nodes per wavelength). Peak accelerations also contain higher
    frequencies, which depend on the mesh and the time step. Below 4 Hz (a
    zero-phase low-pass filter applied to every history) the elastic center
    ratios are **1.38-3.02**. The plastic ones are **0.35-0.64** horizontally at
    Sites 1 and 2, **1.31-1.54** at Site 3, and **1.43-1.79** vertically: the
    same conclusions.

## Run the Example

=== "1. Configure"

    Set `DRM_ROOT` near the top of the script to the directory of the
    regional records:

    ```python
    DRM_ROOT = Path("/path/to/drm_inputs")
    ```

    That directory must contain SW4's wave field, one record per site:

    ```text
    femorax/HaywardFault_SW4_DRM_Site1.h5drm
    femorax/HaywardFault_SW4_DRM_Site2.h5drm
    femorax/HaywardFault_SW4_DRM_Site3.h5drm
    ```

=== "2. Run"

    From the repository root in your configured Femora environment:

    ```bash
    python examples/domain_reduction_method/basin.py
    ```

    Femora runs the nine cases in turn, each in its own folder under
    `example_outputs/basin/build`, then reduces them:

    ```python
    --8<-- "examples/domain_reduction_method/basin.py:run"
    ```

    ```python
    --8<-- "examples/domain_reduction_method/basin.py:run-all"
    ```

    The probe histories, a summary of the peaks and images of the comparisons
    are written to `example_outputs/basin/responses`. The probes are at the
    center `(0, 0, 0)`, near the edge `(48, 0, 0)` and outside the basin
    `(60, 0, 0)`, in meters.

=== "3. Customize"

    Change the basin wave speeds or material parameters to explore stiffness
    and strength effects. Set `NO_PHYSICAL_DAMPING = True` to examine the
    contribution of physical viscous damping, keeping the no-basin case as
    the common background for peak ratios.

??? note "Run this example in OpenSees"

    The same script also writes the model for OpenSees. Three things differ
    from the Femora run:

    - **The records.** OpenSees negates z when it reads an H5DRM record, so it
      reads a copy of SW4's wave field with the z motion negated, in
      `opensees/` beside `femorax/` under `DRM_ROOT`. Both programs then see
      the same field.
    - **The partitions.** The model is cut into 96 parts for OpenSeesMP: 32 for
      the physical soil and 64 for the absorber (`num_partitions` in step 3).
    - **The procedure.** The stages carry OpenSees' own procedure as `opensees`
      components: two static gravity phases of ten steps each (energy-increment
      tolerance `1e-8` with factor-once Modified Newton, then `1e-5` with
      Modified Newton after the plastic switch), then explicit shaking with
      `ExplicitDifference` and a diagonal system at Femora's step, 1.96e-4 s.
      Earlier versions of this page used implicit steps of 0.01 s, which are
      too coarse for the yielding basin.

    With this procedure the two programs agree closely away from the DRM
    layer: over the first 6 s at Site 1, the plastic basin's surface
    accelerations at the center and near the edge correlate above 0.999, and
    their peaks agree within 1.3 %. On the layer itself, at the outside probe
    (60, 0, 0), the accelerations differ more (peaks within 15 %), because
    Femora's DRM forces include the damping of the layer and OpenSees' do
    not.

    ```python
    --8<-- "examples/domain_reduction_method/basin.py:opensees"
    ```

    The workflow exports the nine cases, solves them on Stampede3, and reduces
    the results with the same postprocessor. Set `DRM_ROOT` to a directory
    readable by the remote compute nodes, and `app_id` and `allocation` in
    `fm.submit(...)` for your account.

    ```python
    --8<-- "examples/domain_reduction_method/basin.py:export"
    ```

    ```python
    --8<-- "examples/domain_reduction_method/basin.py:workflow"
    ```

    ```python
    --8<-- "examples/domain_reduction_method/basin.py:submission"
    ```

    ```bash
    python examples/domain_reduction_method/basin.py --opensees
    femora jobs track
    ```

    The workflow builds the nine cases one after another, then runs each
    site's three 96-rank solves at once, using all 288 cores. Postprocessing
    starts after all solves. Solver logs and the exported Tcl come back with
    the workflow outputs; the raw VTKHDF remains in the remote workspace under
    `build/<case>/results`.

??? example "View the complete Python script"
    ```python
    --8<-- "examples/domain_reduction_method/basin.py"
    ```
