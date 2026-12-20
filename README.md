<div align="center">
  <img src="https://raw.githubusercontent.com/GeotechUW/Femora/main/website/ReadMe.png" alt="Femora" width="350">

  <p><em>Dynamic soil-structure interaction analysis in Python</em></p>

  <p>
    <a href="https://pypi.org/project/femora/"><img src="https://img.shields.io/pypi/v/femora?color=blue&label=PyPI" alt="PyPI version"/></a>
    <a href="https://pypi.org/project/femora/"><img src="https://img.shields.io/pypi/pyversions/femora" alt="Python versions"/></a>
    <a href="https://github.com/GeotechUW/Femora/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-Apache_2.0-blue.svg" alt="Apache-2.0 license"/></a>
    <a href="https://femora.io/docs/"><img src="https://img.shields.io/badge/docs-femora.io-brightgreen" alt="Documentation"/></a>
  </p>
</div>

---

**Femora** (Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis) is a Python
library for dynamic soil-structure interaction (SSI) analysis: large 3D models of soil,
foundations and structures under earthquake loading. You build a model from reusable parts
(soil layers, piles, foundations, buildings and the interfaces between them), run it on your
own computer with `model.run()`, and read the results in Python. The same model can also be
exported as an OpenSees Tcl script.

## Features

- **Models from reusable parts.** Mesh parts for soil, beams and structures, assembled into one
  model and inspected in 3D with PyVista while you write the script.
- **Soil and structures.** Brick elements, elastic and multi-yield soil materials, beams and
  braces with fiber sections, embedded piles and foundations with contact and separation.
- **Earthquake input.** Base excitation, the Domain Reduction Method (DRM) and absorbing
  boundaries (PML and damping layers).
- **Staged analyses.** Gravity, construction in stages, pushovers and dynamic shaking, written
  as an ordered process.
- **Built-in solver.** `model.run()` runs the analysis on your CPU cores; results are written as
  VTKHDF files and read with `femora.results`.
- **High-performance computing.** Partitioned models and job scripts for clusters.

## Installation

```bash
pip install femora
```

Femora needs Python 3.9 or newer. On Linux (x86-64 and ARM) and on macOS with Apple Silicon,
this also installs the solver used by `model.run()`. On other systems Femora builds models
and exports them for OpenSees.

Check what a local run will use:

```python
import femora as fm

fm.info()
```

For notebooks, install `pip install "femora[jupyter]"`. To work on Femora itself:

```bash
git clone https://github.com/GeotechUW/Femora.git
cd Femora
pip install -e .
```

More options are on the [installation page](https://femora.io/docs/installation/).

## Quick start

A four-metre steel cantilever with a downward load at its tip:

```python
import femora as fm

model = fm.Model()
section = model.section.beam.elastic(
    user_name="cantilever_section",
    E=200.0e9, A=0.04, Iz=1.333333333e-4, Iy=1.333333333e-4, G=76.923e9, J=2.25e-4,
)
transformation = model.transformation.transformation3d(
    transf_type="Linear", vecxz_x=0.0, vecxz_y=0.0, vecxz_z=1.0,
)
beam = model.element.beam.disp(
    ndof=6, section=section, transformation=transformation, numIntgrPts=2,
)
model.meshpart.line.single_line(
    user_name="cantilever", element=beam,
    x0=0.0, y0=0.0, z0=0.0, x1=4.0, y1=0.0, z1=0.0, number_of_lines=4,
)
model.assembler.create_section(meshparts=["cantilever"])
model.assembler.assemble()

model.constraint.sp.fix_x(xCoordinate=0.0, dofs=[1, 1, 1, 1, 1, 1], tol=1.0e-9)
tip = model.mask.nodes.near_point(point=(4.0, 0.0, 0.0), radius=1.0e-9)
load = model.pattern.plain(time_series=model.time_series.linear(factor=1.0))
load.add_load.node(node_mask=tip, values=[0.0, 0.0, -1000.0, 0.0, 0.0, 0.0])

recorder = model.recorder.vtkhdf(name="cantilever", resp_types=["disp"])
model.process.add_step(load, "The tip load")
model.process.add_step(recorder, "Record the displacements")
model.process.add_step(model.analysis.static(steps=10), "Apply the load in equal steps")

results = model.run()
with results.open() as response:
    tip_node = response.nearest_point((4.0, 0.0, 0.0), tolerance=1.0e-6)
    displacement = response.point_history("displacement", tip_node, component="z")
print(f"Tip displacement = {displacement[-1] * 1000:.3f} mm")
```

The [Elastic Cantilever tutorial](https://femora.io/docs/tutorials/elastic-cantilever/) explains
each step and compares the result with beam theory.

## Examples

The [tutorials and examples](https://femora.io/docs/tutorials-and-examples/) on the website show
each model with its results. Their scripts are in [`examples/`](https://github.com/GeotechUW/Femora/tree/main/examples):

| Folder | Models |
|---|---|
| `tutorials/` | elastic cantilever, cyclic loading of steel, reinforced-concrete fiber column, uniform damping, seismic waves with DRM |
| `site_response/` | layered elastic and nonlinear soil columns, a partitioned soil domain, a deconvolved Ricker wave |
| `construction/` | staged construction, embankment construction |
| `soil_structure_interaction/` | laterally loaded pile, dynamic pile-soil interaction, two-pile bents, foundation contact and separation |
| `domain_reduction_method/` | elastic and plastic basin |
| `buildings/` | steel concentrically braced frame |

## Documentation

The documentation is at **[femora.io/docs](https://femora.io/docs/)**:
[installation](https://femora.io/docs/installation/),
[getting started](https://femora.io/docs/getting_started/),
[concepts](https://femora.io/docs/concepts/),
[tutorials and examples](https://femora.io/docs/tutorials-and-examples/),
[API reference](https://femora.io/docs/reference/) and
[performance and scaling](https://femora.io/docs/verification/performance-and-scaling/).

## Contributing

Bug reports and feature requests are welcome in
[GitHub Issues](https://github.com/GeotechUW/Femora/issues). To contribute code, read
[CONTRIBUTING.md](https://github.com/GeotechUW/Femora/blob/main/CONTRIBUTING.md), then open a
pull request; run `pytest tests/` before you do.

## License

Femora is licensed under the [Apache License 2.0](https://github.com/GeotechUW/Femora/blob/main/LICENSE).
The solver package that `pip install femora` adds (`femorax`) has its own terms, shown with the
package.

## Citing Femora

If you use Femora in your research, please cite it as:

```bibtex
@software{femora2025,
  author    = {Amin Pakzad and Pedro Arduino},
  title     = {{Femora}: {F}ast {E}fficient {M}eta-modeling for {O}pen{S}ees-based {R}esilience {A}nalysis},
  year      = {2025},
  url       = {https://github.com/GeotechUW/Femora},
  note      = {University of Washington}
}
```

## Contact

**Amin Pakzad**, [amnp95@uw.edu](mailto:amnp95@uw.edu), University of Washington<br>
**Pedro Arduino**, [parduino@uw.edu](mailto:parduino@uw.edu), University of Washington
