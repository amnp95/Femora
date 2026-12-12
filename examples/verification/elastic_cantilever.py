# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Check a cantilever's vertical displacement at each load increment.

Femora runs the model locally. Set FEMORA_OPENSEES for an additional
comparison with an external OpenSees executable.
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
model = fm.Model(model_name="elastic_cantilever", model_path=str(OUTPUT_DIR))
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
    name="cantilever",
    resp_types=["disp"],
)
model.process.add_step(load, "The tip load")
model.process.add_step(recorder, "Record the displacements")
model.process.add_step(model.analysis.static(steps=STEPS), "Apply the load in equal steps")
# --8<-- [end:process]


# 6. Run the analysis and read the vertical displacement at the tip.
# --8<-- [start:run]
results = model.run()
# --8<-- [end:run]

# --8<-- [start:read]
with results.open() as response:
    tip_node = response.nearest_point((LENGTH, 0.0, 0.0), tolerance=1.0e-6)
    load_factor = response.times
    displacement = response.point_history("displacement", tip_node, component="z")

print(f"  Tip displacement {displacement[-1]:.12e} m")
print(f"  Saved run {results.manifest}")
# --8<-- [end:read]


# 7. Check all increments against the Euler-Bernoulli solution.
# --8<-- [start:verify]
exact = TIP_LOAD * LENGTH**3 / (3.0 * ELASTIC_MODULUS * SECOND_MOMENT)
analytical = exact * load_factor
error = np.max(np.abs(displacement - analytical)) / abs(exact)
print(f"  FemoraX maximum relative error {error:.1e}")
if not np.isfinite(error) or error > TOLERANCE:
    raise RuntimeError("The tip displacement differs from P L^3 / (3 E I)")
# --8<-- [end:verify]

curves = [("femorax", -1.0e3 * displacement, -TIP_LOAD * load_factor / 1.0e3)]


# 8. Optionally export the same model and run OpenSees separately.
# --8<-- [start:opensees]
opensees = os.environ.get("FEMORA_OPENSEES")
if opensees:
    folder = results.output_dir / "opensees"
    folder.mkdir()
    tcl_file = folder / "elastic_cantilever.tcl"
    model.export_to_tcl(filename=str(tcl_file), progress_callback=lambda *_: None)
    log = folder / "run.log"
    with log.open("w") as output:
        subprocess.run(
            [opensees, tcl_file.name], cwd=folder, stdout=output,
            stderr=subprocess.STDOUT, check=True,
        )
    if "FEMORA_PROGRESS|ERROR" in log.read_text():
        raise RuntimeError(f"OpenSees failed. See {log}")

    with fm.results.open(str(folder / "cantilever*.vtkhdf")) as reference:
        point = reference.nearest_point((LENGTH, 0.0, 0.0), tolerance=1.0e-6)
        factors = reference.times
        uz = reference.point_history("displacement", point, component="z")

    opensees_error = np.max(np.abs(uz - exact * factors)) / abs(exact)
    print(f"  OpenSees maximum relative error {opensees_error:.1e}")
    if not np.isfinite(opensees_error) or opensees_error > TOLERANCE:
        raise RuntimeError("The OpenSees tip displacement differs from P L^3 / (3 E I)")
    curves.insert(0, ("opensees", -1.0e3 * uz, -TIP_LOAD * factors / 1.0e3))
# --8<-- [end:opensees]


# 9. Plot downward deflection and load as positive magnitudes in mm and kN.
factor = np.linspace(0.0, 1.0, STEPS + 1)
curves.append(("reference", -1.0e3 * exact * factor, -TIP_LOAD * factor / 1.0e3))
save_overlay(OUTPUT_DIR / "elastic_cantilever.png", "Tip deflection (mm)", "Tip load (kN)", curves)
