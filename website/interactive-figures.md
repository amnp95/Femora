# Shared 3D documentation viewer

Three.js r170 is hosted once in `assets/vendor/three/` with its MIT license.
All figures share `viewer.html`, `viewer.js`, and `viewer.css`; do not copy the
library or orbit controls into individual examples.

Add geometry in an ES module under `assets/scenes/`. Export
`createScene(root)` returning `{renderer, camera, target, render, width, height}`.
Append the canvas and any projected labels to `root`. The camera uses Z up.
`render()` must draw the scene and update labels after a camera change.
Scene modules import Three.js from `../vendor/three/three.module.js`.

Embed using a path relative to the built page. Raw HTML iframe URLs are not
rewritten by MkDocs. For a page built at `examples/basin/index.html`:

```html
<iframe src="../../assets/viewer/viewer.html?scene=../scenes/basin-regional.js&amp;fallback=../examples/basin/regional_3d.png"
        title="Descriptive figure title" loading="lazy"
        style="width:100%;height:clamp(340px,65vw,720px);border:0"></iframe>
```

Include an ordinary static-image link outside the iframe for printing and
readers without JavaScript. Scene modules and fallback images must be same-origin
assets. Geometry uses fixed logical dimensions; the shared viewer scales it
to fit the available space. No animation loop runs while idle.

## Shared result plots

The browser draws SVG from saved JSON. Neither MkDocs nor the browser runs
a solver. Include the stylesheet and module once on a page, then add one
element per plot. These paths assume a page under `tutorials/<name>/`.

```html
<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js"></script>

<femora-plot src="../../assets/tutorials/elastic-cantilever/results.json"
             name="shape" size="standard">
  The tip moves 0.800 mm downward at full load.
</femora-plot>
```

Choose `compact` (380 px), `standard` (500 px, default) or `wide` (760 px).
Use `size="full"` to fill the available column or the CSS variable
`--plot-width` for a custom maximum. For a long time history, combine
`size="full" height="190"` to keep the chart shallow as the page widens.
Height is in pixels with a minimum of 180. Omit it to scale both axes together.
The text inside
the element describes the result if JavaScript or the data is unavailable.
Set `decimals="2"` on `<femora-plot>` to show up to two decimal places
on both axes and in the cursor readout. Use `decimals="3"` for finer
values such as drift percentages. Trailing zeros are omitted. Choose enough
places to distinguish adjacent ticks. With no setting, the plot uses six
significant digits. Formatting leaves the data and curve positions unchanged.

Hover over a curve or focus the plot and use the left and right arrow keys
to inspect samples.

Use `series="Femora, Analytical"` to show selected labels from a shared
dataset. Omit the attribute to display every series in the original order.

Each key in the same-origin JSON file names one plot. Specify axis labels
with units and one or more series of numeric coordinate pairs in draw order.
Put markers last so they remain visible where curves coincide.

```json
{
  "load": {
    "x": "Displacement (mm)",
    "y": "Load (kN)",
    "series": [
      {"label": "Theory", "kind": "line", "points": [[0, 0], [0.8, 1]]},
      {"label": "Femora", "kind": "scatter", "points": [[0.4, 0.5], [0.8, 1]]}
    ]
  }
}
```

A `bar` series draws one bar from zero to each point. Bar series in one
plot stand side by side at each x value, in draw order, and their group
fills 70% of the closest spacing between x values. Bar plots include zero
on the y axis, extend the x axis by half a spacing at both ends and draw
horizontal grid lines only. An optional `yReference` value draws a dashed
line over the data, such as 1 for a ratio, and an optional `xReference`,
one value or a list, draws dashed vertical lines, such as a yield moment.
To place three plots in a row, wrap them in `<div class="plot-row">`; the
row stacks on narrow screens. Six or nine plots in one row element form a
grid of three columns; `<div class="plot-row plot-cols-2">` makes a grid of
two and `plot-cols-4` a grid of four, which shows two columns on medium
screens. Above a grid, `<div class="plot-row plot-titles">` with one `<span>`
per column titles the columns; it is hidden when the grid stacks, so name
the column in each plot's axis label as well. Give the grid's plots `legend="none"` and
add one plot with `legend="only"` above it: that element draws only the
legend of the plot it names.

```json
{
  "center_x": {
    "x": "Site",
    "y": "X peak ratio",
    "xTicks": [1, 2, 3],
    "yTicks": [0, 1, 2, 3, 4, 5],
    "yReference": 1,
    "series": [
      {"label": "Elastic basin", "kind": "bar", "points": [[1, 2.1], [2, 2.61], [3, 4.35]]},
      {"label": "Plastic basin", "kind": "bar", "points": [[1, 0.46], [2, 0.62], [3, 1.36]]}
    ]
  }
}
```

### Refresh the cantilever results

From the Femora checkout, run `python scripts/cantilever_plots.py` with
FemoraX available. This executes the tutorial once in a temporary directory,
checks the ten load steps and five nodal displacements against beam theory,
then saves the reduced data. Review the JSON diff alongside any model changes.

Use `python scripts/cantilever_plots.py --check` to rerun the example and
fail on stale data without rewriting it. The solver-backed test runs this
check when FemoraX is available. Both commands are separate from the site build.

For large analyses, extract a small set of histories, profiles or envelope
points from an existing run offline. Keep full recorder files outside the site.

### Reinforced-concrete column

Run `python scripts/rc_fiber_column_plots.py` with `FEMORA_OPENSEES` set
to regenerate the two tutorial plots, the comparison and the section data.
Add `--check` to verify the snapshots. Only the comparison generator needs
OpenSees. The section viewer reads the concrete patches and steel bar
positions from `section.json`. Building the site runs neither solver.

### Cyclic material plots

Run `python scripts/steel02_plots.py --check` to check the axial force at
every step, the initial Steel02 loading curve and the saved cyclic response.
Set `FEMORA_OPENSEES` to an OpenSees executable with VTKHDF support to compare
extensions and end forces at every step. Omit `--check` to regenerate the JSON.

Keep samples in loading order. Sorting by strain would connect different
branches of a hysteresis loop. The Steel02 example samples more densely
near the reversals and retains the final unloaded point. Optional `xTicks`
and `yTicks` arrays set axis limits and labels. Give increasing values that
span all points, including zero where useful.

### Soil columns

Run `python website/scripts/generate_site_response_example_assets.py` from
the repository root with Femora installed. Add `--check` to verify the saved
assets. The script assembles both examples, checks the brick geometry and
stores the two sets of tags in one profile. The website reads the saved
files without running either model. Use `variant=elastic` or
`variant=nonlinear` with the shared `soil-column.js` scene. Gallery cards add
`preview=1` to fit the mesh to the card and hide the controls. The full
viewer uses `assets/examples/soil-column/profile.svg` as a fallback.

Run `python scripts/nonlinear_soil_column_plots.py` to refresh the nonlinear
response plots with Femora. Add `--check` to compare a new run with the
published data. The loop follows the recorder order so unloading paths are
preserved. The TACC comparisons are separate from these generated plots.

### Laterally loaded pile

Run `python scripts/pile_plots.py` from the repository root to update
the three profiles. Add `--check` to verify the saved data. The generator
keeps all 21 nodal displacements and the signed shear and moment magnitude
at the lower end of each of the 20 beams.

Set `make_movie = True` in the last section of the example to render the
movie with PyVista and `imageio-ffmpeg`. Copy `pile-motion.mp4` from the
run folder to `website/docs/assets/examples/laterally-loaded-pile/`.

Run `python website/scripts/generate_laterally_loaded_pile_example_assets.py`
to refresh the mesh separately, or add `--check` to verify it. The generator
assembles the example without running an analysis. It saves the exterior
faces of the full soil mesh and of the selected interface cells, together
with the pile nodes and radius. The page and gallery read the same mesh.

To refresh the paired profiles, set `FEMORA_OPENSEES` to the OpenSees executable and run `python scripts/pile_comparison.py`. The command
runs the gallery model at four interface penalties in a temporary directory and writes
`comparison.json` after the four OpenSees runs and the Femora run pass
the comparison check. Rebuild the docs to display the overlays.

### Staged construction

Run `python scripts/staged_construction_plots.py --check` to verify the four
stages, the single-placement reference and the gallery mesh. Omit `--check`
to refresh the snapshots. Setting `FEMORA_OPENSEES` also checks the final
gravity increment of the single placement. The optional `breaks` list in a
line series contains zero-based indices at which new polylines start.
This keeps lift profiles separate at a common elevation.

### Embankment construction

Run `python scripts/embankment_plots.py` to regenerate the six settlement
maps and the ground profiles. Use `--check` to verify the snapshots. The
generator checks symmetry and vertical equilibrium. The shared 3D viewer
reads the brick connectivity, nodal displacements in mm and cell stresses
in kPa from `fields.json`. The gallery uses only the small settlement
snapshot in `stages.json`. The documentation build does not run the model.

### Rotated two-pile bent

Run the example once for each `ANGLE` (0, 30, 60 and 90), then run
`python scripts/rotated_bent_plots.py example_outputs/rotated_two_pile_bent`.
The script reads the newest run of each angle and writes `free_field.json`,
`bent_top.json` and `moments.json`. Add `--check` to verify the saved data
against the same runs. No test reruns the example, because each angle takes
about 15 minutes even on a GPU. The histories keep every recorded sample
from 10 to 40 s. The moment profiles keep the envelope at both ends of the
left pile's 20 beams below the cap, with the measured envelopes as markers
and the section's first yield moment as dashed lines. Both components are
written at every angle, the measured curve only where the test had sensors,
and each of the three grids shares one axis range.

### Elastic and plastic basin

Run the example, then `python scripts/basin_plots.py example_outputs/basin/responses`.
The script reads the probe histories that `generate_results` writes and saves
`center.json` and `peaks.json`. Add `--check` to verify the saved data against
the same histories. Each center plot holds the three cases; the page shows one
basin with the no-basin background through the `series` attribute, so the
elastic and plastic tabs share each plot's range. The histories keep every
recorded sample of the first 20 s, which hold every peak. The bar plots hold the peak ratios at the center and near-edge
probes, with one range for all of them.

### Boundary effects in dynamic pile-soil interaction

Run the example once for each `BOUNDARY` (`"Fixed"`, `"PML"` and
`"Rayleigh"`), then run
`python scripts/dynamic_pile_plots.py example_outputs/dynamic_pile_soil_interaction`.
The script reads the newest run of each boundary and writes `boundaries.json`.
It also runs the example's deconvolution again, without an analysis, and writes
the surface target and the incident motion to `incident.json`.
Add `--check` to verify the saved data against the same runs. No test reruns
the example, because the three runs take several minutes together. The
histories keep every recorded sample of the 12 s: the pile head's and the
ground's x displacement and the ground's z displacement 4 m from the pile.
`python scripts/dynamic_pile_movie.py example_outputs/dynamic_pile_soil_interaction`
reads the same runs and writes `boundaries.mp4`, the three sections at y = 0
played together over the first 3 s, in about two minutes.

### Two-pile bent under DRM excitation

Run the example, then
`python scripts/two_pile_bent_plots.py example_outputs/two_pile_bent_drm`.
The script reads the newest run and writes `response.json`. Add `--check` to
verify the saved data against the same run. No test reruns the example,
because the run takes about a minute on one NVIDIA H200. The head histories
keep every recorded sample of the 4 s. The pile envelopes keep the largest and
smallest x displacement at each of a pile's 17 beam nodes, and the bending
moment about y at the beam nodes above the ground and at the middle of each
buried beam. Both profiles get axes centred on zero.
`python scripts/two_pile_bent_movie.py example_outputs/two_pile_bent_drm`
reads the same run and writes `bent-motion.mp4`, the 3D movie, in about a
minute.

### Meshes of the two PML examples

Run `python website/scripts/generate_pml_example_assets.py` to refresh the
`mesh.json` of the dynamic pile and two-pile bent examples, or add `--check` to
verify them. The generator assembles each example without running an analysis,
once for every outer boundary the example offers. It saves the exterior faces of
each soil layer, of the DRM layer (the outer brick layer of the physical soil)
and of each absorbing layer, with the beam elements, their radius and the nodal
masses. Both pages show them with `assets/scenes/soil-structure-pml.js`.
