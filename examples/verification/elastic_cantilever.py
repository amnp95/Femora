# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Check a cantilever's vertical displacement at each load increment.

Set FEMORA_OPENSEES or FEMORA_FEMORAX to run a solver, or set both to
compare their results with the Euler-Bernoulli solution.
"""

# 1. Define the cantilever in metres, newtons and pascals.
# --8<-- [start:configuration]
import os
import subprocess
from pathlib import Path

import femora as fm
import numpy as np

from backends import save_overlay

LENGTH = 4.0
TIP_LOAD = -1_000.0
ELASTIC_MODULUS = 200.0e9
AREA = 0.04
SECOND_MOMENT = 1.333333333e-4
SHEAR_MODULUS = 76.923e9
TORSIONAL_CONSTANT = 2.25e-4
STEPS = 10
TOLERANCE = 1.0e-9

OUTPUT_DIR = Path("example_outputs") / "verification" / "elastic_cantilever"
# --8<-- [end:configuration]


# 2. Give each element the same section and local axes.
# --8<-- [start:model]
model = fm.Model(model_name="elastic_cantilever")
section = model.section.beam.elastic(
    user_name="cantilever_section",
    E=ELASTIC_MODULUS,
    A=AREA,
    Iz=SECOND_MOMENT,
    Iy=SECOND_MOMENT,
    G=SHEAR_MODULUS,
    J=TORSIONAL_CONSTANT,
)
transformation = model.transformation.transformation3d(
    transf_type="Linear",
    vecxz_x=0.0,
    vecxz_y=0.0,
    vecxz_z=1.0,
)
beam = model.element.beam.disp(
    ndof=6,
    section=section,
    transformation=transformation,
    numIntgrPts=2,
)
# --8<-- [end:model]


# 3. Divide the member into four elements along global X.
# --8<-- [start:mesh]
model.meshpart.line.single_line(
    user_name="cantilever",
    element=beam,
    x0=0.0, y0=0.0, z0=0.0,
    x1=LENGTH, y1=0.0, z1=0.0,
    number_of_lines=4,
)
model.assembler.create_section(["cantilever"], num_partitions=0, merge_points=True)
model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
# --8<-- [end:mesh]


# 4. Clamp the left end and load the right end downward.
# --8<-- [start:load]
model.constraint.sp.fix_x(
    xCoordinate=0.0,
    dofs=[1, 1, 1, 1, 1, 1],
    tol=1.0e-9,
)
tip = model.mask.nodes.near_point(point=(LENGTH, 0.0, 0.0), radius=1.0e-9)
load = model.pattern.plain(time_series=model.time_series.linear(factor=1.0))
load.add_load.node(node_mask=tip, values=[0.0, 0.0, TIP_LOAD, 0.0, 0.0, 0.0])
# --8<-- [end:load]


# 5. Start recording before applying the load in equal increments.
# --8<-- [start:process]
recorder = model.recorder.vtkhdf(
    file_base_name="cantilever.vtkhdf",
    resp_types=["disp"],
)
model.process.add_step(load, "The tip load")
model.process.add_step(recorder, "Record the displacements")
model.process.add_step(model.analysis.static(steps=STEPS), "Apply the load in equal steps")
# --8<-- [end:process]


# 6. Keep the recorder files separate for the two solvers.
# --8<-- [start:export]
opensees_dir = OUTPUT_DIR.resolve() / "opensees"
femorax_dir = OUTPUT_DIR.resolve() / "femorax"
for folder in (opensees_dir, femorax_dir):
    (folder / "results").mkdir(parents=True, exist_ok=True)

model.set_results_folder("results")
tcl_file = opensees_dir / "elastic_cantilever.tcl"
model_file = femorax_dir / "elastic_cantilever.femorax.h5"

model.export_to_tcl(filename=str(tcl_file), progress_callback=lambda *_: None)
model.export(str(model_file))
# --8<-- [end:export]


# 7. Run each configured solver from its own directory.
# --8<-- [start:run]
opensees = os.environ.get("FEMORA_OPENSEES")
femorax = os.environ.get("FEMORA_FEMORAX")

for folder, command in [
    (opensees_dir, [opensees, tcl_file.name]),
    (femorax_dir, [femorax, "run", model_file.name]),
]:
    if not command[0]:
        continue

    log = folder / "run.log"
    with log.open("w") as output:
        result = subprocess.run(command, cwd=folder, stdout=output, stderr=subprocess.STDOUT)

    # OpenSees can report an analysis error and still return zero.
    messages = log.read_text()
    if result.returncode or "FEMORA_PROGRESS|ERROR" in messages:
        print("\n".join(messages.splitlines()[-15:]))
        raise RuntimeError(f"{folder.name} failed. See {log}")
# --8<-- [end:run]


# 8. Compare each recorded displacement with the exact load path.
# --8<-- [start:verify]
exact = TIP_LOAD * LENGTH**3 / (3.0 * ELASTIC_MODULUS * SECOND_MOMENT)
failed = False
curves = []

for folder in (opensees_dir, femorax_dir):
    backend = folder.name
    pattern = folder / "results" / "cantilever*.vtkhdf"
    if not list(pattern.parent.glob(pattern.name)):
        print(f"  {backend:8s}: not run")
        continue

    with fm.results.open(str(pattern)) as results:
        tip_node = results.nearest_point((LENGTH, 0.0, 0.0), tolerance=1.0e-6)
        load_factor = np.asarray(results.times)
        displacement = np.asarray(results.point_history("displacement", tip_node, component="z"))

    analytical = exact * load_factor
    error = np.max(np.abs(displacement - analytical)) / abs(exact)
    failed |= error > TOLERANCE
    print(f"  {backend:8s}: tip {displacement[-1]:.12e} m, P L^3 / (3 E I) {exact:.12e} m, error {error:.1e}")
    curves.append((backend, -1.0e3 * displacement, -TIP_LOAD * load_factor / 1.0e3))
# --8<-- [end:verify]


# 9. Plot downward deflection and load as positive magnitudes in mm and kN.
factor = np.linspace(0.0, 1.0, STEPS + 1)
curves.append(("reference", -1.0e3 * exact * factor, -TIP_LOAD * factor / 1.0e3))
save_overlay(OUTPUT_DIR / "elastic_cantilever.png", "Tip deflection (mm)", "Tip load (kN)", curves)
if failed:
    raise RuntimeError("The cantilever's tip displacement differs from P L^3 / (3 E I)")
