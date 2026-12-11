# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Verification: a soil box driven by the Domain Reduction Method, OpenSees and FemoraX.

An 8 m deep box of elastic soil is driven by an H5DRM pattern: the free field of
a Ricker pulse at the surface, propagated through the layer by Femora's
``TransferFunction.createDRM`` and applied as effective forces on the box's
outer layer of elements. With nothing in the box to scatter the waves, the
motion inside must be the free field. The surface centre's displacement and
acceleration are compared with the free field in the H5DRM file, and the two
programs with each other: with the same procedure (Newmark at the file's time
step) and with each program's own default (FemoraX explicit).

The file's accelerations are set to the second differences of its
displacements before the runs: ``createDRM`` writes the acceleration dataset in
the record's own unit (g here) and the displacements in metres, and both
programs read both datasets. With these lumped-mass bricks the accelerations do
not enter the effective forces (the mass couples no node across the layer);
with a consistent-mass layer the g-unit accelerations would move the box away
from the free field in both programs alike.

Run with ``FEMORA_OPENSEES`` and ``FEMORA_FEMORAX`` set to the two executables.
"""

from __future__ import annotations

import math
from pathlib import Path

import femora as fm
import h5py
import numpy as np
import pyvista as pv
from femora.tools.transferFunction import TimeHistory, TransferFunction
from femora.utils.paths import motions_dir

from backends import export_both, run_both, save_overlay


# --8<-- [start:configuration]
SOIL_E, SOIL_NU, SOIL_RHO = 2.0e8, 0.4, 2100.0  # Pa, -, kg/m^3
BOX = (-5.0, 5.0, -2.0, 2.0, -8.0, 0.0)
DIVISIONS = (20, 8, 16)  # 0.5 m bricks
FINAL_TIME = 0.4  # s; the free field file ends at 0.412 s, and OpenSees stops at its last sample
FREE_FIELD_TOLERANCE = 5.0e-2  # the box's surface against the free field, of the peak
SAME_PROCEDURE_TOLERANCE = 1.0e-8
OUTPUT_DIR = Path("example_outputs") / "verification" / "drm_box"
# --8<-- [end:configuration]


def write_free_field(path: Path) -> Path:
    """Write the H5DRM file of a Ricker pulse at the surface of the layer."""
    # --8<-- [start:free-field]
    x0, x1, y0, y1, z0, z1 = BOX
    nx, ny, nz = DIVISIONS
    box = pv.RectilinearGrid(np.linspace(x0, x1, nx + 1), np.linspace(y0, y1, ny + 1),
                             np.linspace(z0, z1, nz + 1)).cast_to_unstructured_grid()
    surface = TimeHistory.load(acc_file=str(motions_dir() / "ricker_surface.acc"),
                               time_file=str(motions_dir() / "ricker_surface.time"), unit_in_g=True, gravity=9.81)
    vs = math.sqrt(SOIL_E / (2.0 * (1.0 + SOIL_NU)) / SOIL_RHO)
    transfer = TransferFunction(soil_profile=[{"h": z1 - z0, "vs": vs, "rho": SOIL_RHO, "damping": 0.0}],
                                rock={"vs": 8000.0, "rho": 2000.0, "damping": 0.0}, f_max=180.0)
    incident, _, _ = transfer.deconvolve(surface, return_all=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    transfer.createDRM(box, props={"shape": "box"}, time_history=incident, filename=str(path))
    with h5py.File(path, "r+") as f:  # accelerations consistent with the displacements (createDRM writes them in g)
        u = f["DRM_Data/displacement"][()]
        dt = float(f["DRM_Metadata/dt"][()])
        a = np.zeros_like(u)
        a[:, 1:-1] = (u[:, 2:] - 2.0 * u[:, 1:-1] + u[:, :-2]) / dt**2
        f["DRM_Data/acceleration"][...] = a
    # --8<-- [end:free-field]
    return path


def build_model(drm_file: Path, dynamic: dict) -> fm.Model:
    """Build the box with its H5DRM pattern and the given dynamic stage's arguments."""
    # --8<-- [start:model]
    model = fm.Model(model_name="drm_box")
    soil = model.material.nd.elastic_isotropic(user_name="soil", E=SOIL_E, nu=SOIL_NU, rho=SOIL_RHO)
    brick = model.element.brick.ssp(ndof=3, material=soil)  # lumped mass in both programs
    x0, x1, y0, y1, z0, z1 = BOX
    nx, ny, nz = DIVISIONS
    model.meshpart.volume.uniform_rectangular_grid(user_name="soil", element=brick, x_min=x0, x_max=x1, y_min=y0,
                                                   y_max=y1, z_min=z0, z_max=z1, nx=nx, ny=ny, nz=nz)
    model.assembler.create_section(meshparts=["soil"], num_partitions=0, merge_points=True)
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    for side in ("x_min", "x_max", "y_min", "y_max", "z_min"):
        getattr(model.constraint.sp, f"fix_macro_{side}")(dofs=[1, 1, 1], tol=1.0e-6)
    # --8<-- [end:model]

    # --8<-- [start:process]
    drm = model.pattern.h5drm(filepath=drm_file.resolve().as_posix(), factor=1.0, crd_scale=1.0,
                              distance_tolerance=0.01, do_coordinate_transformation=1,
                              transform_matrix=[1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0], origin=[0.0, 0.0, 0.0])
    model.process.add_step(drm, "The free field's effective forces")
    model.process.add_step(model.recorder.vtkhdf(file_base_name="box.vtkhdf", resp_types=["disp", "accel"], delta_t=0.002),
                           "Record the accelerations")
    model.process.add_step(model.analysis.dynamic(final_time=FINAL_TIME, **dynamic), "Shake")
    # --8<-- [end:process]
    return model


def free_field_surface(drm_file: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return the times, x displacement and x acceleration of the free field at the surface, from the H5DRM file."""
    with h5py.File(drm_file, "r") as f:
        xyz = f["DRM_Data/xyz"][()]
        location = f["DRM_Data/data_location"][()].ravel()
        dt = float(f["DRM_Metadata/dt"][()])
        row = 3 * int(location[int(np.argmax(xyz[:, 2]))])
        u = np.asarray(f["DRM_Data/displacement"][row])
        a = np.asarray(f["DRM_Data/acceleration"][row])
    return dt * np.arange(len(u)), u, a


def surface_centre(pattern: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return the recorded times and the surface centre's x displacement and acceleration."""
    with fm.results.open(str(pattern)) as results:
        centre = results.nearest_point((0.0, 0.0, BOX[5]), tolerance=1.0e-6)
        return (np.asarray(results.times), np.asarray(results.point_history("displacement", centre, component="x")),
                np.asarray(results.point_history("acceleration", centre, component="x")))


def main() -> None:
    """Run both procedures and compare the surface centre with the free field."""
    # --8<-- [start:verify]
    drm_file = write_free_field((OUTPUT_DIR / "free_field.h5drm").resolve())
    t_ff, u_ff, a_ff = free_field_surface(drm_file)
    record_dt = t_ff[1] - t_ff[0]
    cases = {"same_procedure": dict(scheme="implicit", dt=record_dt), "own_defaults": dict()}
    failed = False
    for case, dynamic in cases.items():
        runs = export_both(build_model(drm_file, dynamic), OUTPUT_DIR / case, "box")
        run_both(runs)
        found = {}
        for backend in ("opensees", "femorax"):
            pattern = runs.results(backend, "box*.vtkhdf")
            if list(pattern.parent.glob(pattern.name)):
                found[backend] = surface_centre(pattern)
        curves = [(b, t, a) for b, (t, u, a) in found.items()] + [("reference", t_ff, a_ff)]
        save_overlay(OUTPUT_DIR / f"surface_{case}.png", "Time (s)", "Surface acceleration (m/s$^2$)", curves,
                     title=case.replace("_", " ").capitalize(), reference_label="Free field (H5DRM file)")
        for backend, (t, u, a) in found.items():
            du = np.max(np.abs(u - np.interp(t, t_ff, u_ff))) / np.max(np.abs(u_ff))
            da = np.max(np.abs(a - np.interp(t, t_ff, a_ff))) / np.max(np.abs(a_ff))
            print(f"  {case}: {backend} against the free field: displacement {du:.1e}, acceleration {da:.1e} "
                  f"of the peak")
            failed |= max(du, da) > FREE_FIELD_TOLERANCE
        if len(found) == 2:
            (t1, u1, a1), (t2, u2, a2) = found["opensees"], found["femorax"]
            grid = t1[t1 <= min(t1[-1], t2[-1])]
            du = np.max(np.abs(np.interp(grid, t1, u1) - np.interp(grid, t2, u2))) / np.max(np.abs(u_ff))
            da = np.max(np.abs(np.interp(grid, t1, a1) - np.interp(grid, t2, a2))) / np.max(np.abs(a_ff))
            print(f"  {case}: OpenSees against FemoraX: displacement {du:.1e}, acceleration {da:.1e} of the peak")
            failed |= case == "same_procedure" and max(du, da) > SAME_PROCEDURE_TOLERANCE
    if failed:
        raise RuntimeError("The box does not follow the free field, or the programs differ")
    # --8<-- [end:verify]


if __name__ == "__main__":
    main()
