# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================


"""Export the staged 0-degree bent pilot for the adaptive gravity experiment."""

import math
import tempfile
from pathlib import Path

import numpy as np

from femora import Model
from femora.utils.paths import motions_dir

ANGLES = (0, 30, 60, 90)
MOTION_FILE = "CFG2_ax_base_02g_avg.acc"
OUTPUT = Path("example_outputs/rotated_two_pile_bent")


def build_model(angle_degrees, final_time=50.0):
    """Build one configuration with the same global shaking direction.

    Args:
        angle_degrees: Bent orientation in degrees (0, 30, 60 or 90).
        final_time: Duration of the recorded motion to simulate in seconds.

    Returns:
        A model ready for local execution.
    """
    if angle_degrees not in ANGLES:
        raise ValueError("Choose 0, 30, 60 or 90 degrees.")
    # --8<-- [start:setup]
    gravity = 9.81
    model = Model(model_name="rotated_two_pile_bent")
    model.clear_model()
    # --8<-- [end:setup]

    # --8<-- [start:soil]
    # All three mesh layers use the same nonlinear soil; the split at -1 m
    # controls interface coupling, not material assignment.
    soil_density = 1660.0  # 1.66 tonne/m3 in the source model
    nonlinear_material = model.material.nd.pressure_depend_multi_yield(
        user_name="nonlinear_soil",
        nd=3,
        rho=soil_density,
        refShearModul=1.0e8,
        refBulkModul=3.0e8,
        frictionAng=37.0,
        peakShearStra=0.1,
        refPress=80000.0,
        pressDependCoe=0.5,
        PTAng=20.0,
        contrac=0.05,
        dilat1=0.6,
        dilat2=3.0,
        liquefac1=5000.0,
        liquefac2=0.003,
        liquefac3=1.0,
        pa=101000.0,
        c=300.0,
    )
    soil_damping = model.damping.frequency_rayleigh(
        damping_factor=0.05, f1=0.2, f2=20.0,
    )
    soil_region = model.region.element(damping=soil_damping)
    soil_element = model.element.brick.std(
        ndof=3, material=nonlinear_material,
        b1=0.0, b2=0.0, b3=-soil_density * gravity,
        lumped=True,
    )
    # The top layer stays in the model but is excluded from pile coupling.
    model.meshpart.volume.uniform_rectangular_grid(
        user_name="soil_grid_1", element=soil_element, region=soil_region,
        x_min=-15.0, x_max=15.0, y_min=-15.0, y_max=15.0,
        z_min=-28.0, z_max=-14.3, nx=30, ny=30, nz=7,
    )
    model.meshpart.volume.uniform_rectangular_grid(
        user_name="soil_grid_2", element=soil_element, region=soil_region,
        x_min=-15.0, x_max=15.0, y_min=-15.0, y_max=15.0,
        z_min=-14.3, z_max=-1.0, nx=30, ny=30, nz=13,
    )
    model.meshpart.volume.uniform_rectangular_grid(
        user_name="soil_grid_3", element=soil_element, region=soil_region,
        x_min=-15.0, x_max=15.0, y_min=-15.0, y_max=15.0,
        z_min=-1.0, z_max=0.0, nx=30, ny=30, nz=1,
    )
    # --8<-- [end:soil]

    # --8<-- [start:piles]
    aluminum_e = 6.89e10
    aluminum_nu = 0.33
    aluminum_density = 2700.0
    pile_inner_radius, pile_outer_radius = 0.449072, 0.4953
    cap_base_z = 3.9
    cap_top_z = 7.28
    model.material.uniaxial.steel01(
        user_name="Aluminum",
        Fy=2.55e8 if angle_degrees in (0, 90) else 1.3e8,
        E0=aluminum_e, b=0.000001,
    )
    alum_g = aluminum_e / (2.0 * (1.0 + aluminum_nu))
    pile_area = math.pi * (pile_outer_radius**2 - pile_inner_radius**2)
    pile_i = math.pi * (pile_outer_radius**4 - pile_inner_radius**4) / 4.0
    pile_section = model.section.fiber.section(
        user_name="pile_section", GJ=alum_g * 2.0 * pile_i,
    )
    pile_section.add_circular_patch(
        material="Aluminum",
        int_rad=pile_inner_radius,
        ext_rad=pile_outer_radius,
        num_subdiv_circ=48,
        num_subdiv_rad=4,
        y_center=0.0,
        z_center=0.0,
        start_ang=0.0,
        end_ang=360.0,
    )

    # Keep the thesis transformation vector fixed in global coordinates.
    transformation = model.transformation.transformation3d(
        transf_type="PDelta",
        vecxz_x=-1.0,
        vecxz_y=0.0,
        vecxz_z=0.0,
    )
    embedded_pile = model.element.beam.disp(
        ndof=6, section=pile_section, transformation=transformation,
        numIntgrPts=5, massDens=aluminum_density * pile_area,
    )
    upper_pile = model.element.beam.disp(
        ndof=6, section=pile_section, transformation=transformation,
        numIntgrPts=5, massDens=909.0,
    )
    structure_damping = model.damping.uniform(
        dampingRatio=0.07, freql=2.2, freq2=15.0,
    )
    structure_region = model.region.element(damping=structure_damping)
    left_soil = model.meshpart.line.single_line(
        user_name="pile_left_soil", element=embedded_pile, region=structure_region,
        x0=-3.809, y0=0.0, z0=-14.3, x1=-3.809, y1=0.0, z1=0.0,
        number_of_lines=19,
    )
    left_free = model.meshpart.line.single_line(
        user_name="pile_left_free", element=upper_pile, region=structure_region,
        x0=-3.809, y0=0.0, z0=0.0, x1=-3.809, y1=0.0, z1=cap_base_z,
        number_of_lines=6,
    )
    left_cap = model.meshpart.line.single_line(
        user_name="pile_left_cap", element=upper_pile, region=structure_region,
        x0=-3.809, y0=0.0, z0=cap_base_z, x1=-3.809, y1=0.0, z1=5.6,
        number_of_lines=2,
    )

    # The right pile has the same three segments on the other side of the cap.
    right_soil = model.meshpart.line.single_line(
        user_name="pile_right_soil", element=embedded_pile, region=structure_region,
        x0=3.809, y0=0.0, z0=-14.3, x1=3.809, y1=0.0, z1=0.0,
        number_of_lines=19,
    )
    right_free = model.meshpart.line.single_line(
        user_name="pile_right_free", element=upper_pile, region=structure_region,
        x0=3.809, y0=0.0, z0=0.0, x1=3.809, y1=0.0, z1=cap_base_z,
        number_of_lines=6,
    )
    right_cap = model.meshpart.line.single_line(
        user_name="pile_right_cap", element=upper_pile, region=structure_region,
        x0=3.809, y0=0.0, z0=cap_base_z, x1=3.809, y1=0.0, z1=5.6,
        number_of_lines=2,
    )
    # --8<-- [end:piles]

    # --8<-- [start:cap]
    # The solid cap carries its own distributed mass.
    cap_material = model.material.nd.elastic_isotropic(
        user_name="cap_mat", E=aluminum_e, nu=aluminum_nu, rho=aluminum_density,
    )
    cap_element = model.element.brick.std(
        ndof=3, material=cap_material,
        b1=0.0, b2=0.0, b3=-aluminum_density * gravity,
        lumped=True,
    )
    cap_part = model.meshpart.volume.uniform_rectangular_grid(
        user_name="cap", element=cap_element, region=structure_region,
        x_min=-5.72, x_max=5.72,
        y_min=-3.12, y_max=3.12,
        z_min=cap_base_z, z_max=cap_top_z,
        nx=11, ny=6, nz=3,
    )
    left_soil.transform.rotate_z(angle=angle_degrees)
    left_free.transform.rotate_z(angle=angle_degrees)
    left_cap.transform.rotate_z(angle=angle_degrees)
    right_soil.transform.rotate_z(angle=angle_degrees)
    right_free.transform.rotate_z(angle=angle_degrees)
    right_cap.transform.rotate_z(angle=angle_degrees)
    cap_part.transform.rotate_z(angle=angle_degrees)
    # --8<-- [end:cap]

    # --8<-- [start:interfaces]
    # The thesis interface diameter is 1.181 m, larger than the physical pile diameter.
    interface_radius = 1.181 / 2.0
    # Only the two deeper soil grids transfer force to the piles; the top 1 m does not.
    model.interface.beam_solid_interface(
        name="pile_soil_interface_left", beam_part=left_soil,
        solid_parts=["soil_grid_1", "soil_grid_2"],
        radius=interface_radius, n_peri=8, n_long=3,
        penalty_param=1.0e9, g_penalty=True,
    )
    model.interface.beam_solid_interface(
        name="pile_soil_interface_right", beam_part=right_soil,
        solid_parts=["soil_grid_1", "soil_grid_2"],
        radius=interface_radius, n_peri=8, n_long=3,
        penalty_param=1.0e9, g_penalty=True,
    )
    model.interface.beam_solid_interface(
        name="pile_cap_interface_left", beam_part=left_cap,
        solid_parts=["cap"], radius=interface_radius, n_peri=8, n_long=3,
        penalty_param=1.0e9, g_penalty=True,
    )
    model.interface.beam_solid_interface(
        name="pile_cap_interface_right", beam_part=right_cap,
        solid_parts=["cap"], radius=interface_radius, n_peri=8, n_long=3,
        penalty_param=1.0e9, g_penalty=True,
    )

    model.assembler.create_section(meshparts=[
        "pile_left_soil", "pile_left_free", "pile_left_cap",
        "pile_right_soil", "pile_right_free", "pile_right_cap", "cap",
        "soil_grid_1", "soil_grid_2", "soil_grid_3",
    ])
    model.assembler.assemble()
    model.constraint.mp.laminar_boundary(dofs=[1, 2, 3], bounds=(-27.9, 0.0), direction=3)
    model.constraint.sp.fix_macro_z_min(dofs=[1, 1, 1], tol=1.0e-3)
    # --8<-- [end:interfaces]

    # --8<-- [start:excitation]
    record = motions_dir() / MOTION_FILE
    samples = np.loadtxt(record)
    if samples.shape != (4096,) or not np.isfinite(samples).all():
        raise ValueError(f"Expected 4096 finite acceleration samples in {record}")
    motion = model.time_series.path(
        dt=0.0127, filePath=str(record), factor=gravity,
    )
    excitation = model.pattern.uniform_excitation(dof=1, time_series=motion)
    # --8<-- [end:excitation]

    # --8<-- [start:recorders]
    response = model.recorder.vtkhdf(
        name="response", file_base_name="response.vtkhdf",
        resp_types=["disp", "vel", "accel"], delta_t=0.02,
    )
    forces = model.recorder.vtkhdf(
        name="forces", file_base_name="forces.vtkhdf", region=structure_region,
        resp_types=["force3D"], delta_t=0.01,
    )
    # --8<-- [end:recorders]

    # --8<-- [start:analysis]
    structure = [left_soil, left_free, left_cap, right_soil, right_free, right_cap, cap_part]
    # The first action on these elements is activation, so they start inactive.
    soil_gravity = model.analysis.gravity(plastic=False)
    install = model.actions.activate(meshparts=structure)
    structure_gravity = model.analysis.gravity()
    shake = model.analysis.dynamic(final_time=final_time)

    model.process.add_step(soil_gravity, "Settle soil")
    model.process.add_step(install, "Install piles and cap")
    model.process.add_step(structure_gravity, "Balance soil and bent")
    model.process.add_step(excitation, "Apply the horizontal base motion")
    model.process.add_step(response, "Record the soil and structure")
    model.process.add_step(forces, "Record pile end forces")
    model.process.add_step(shake, "Shake the bent")
    # --8<-- [end:analysis]
    return model


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", action="store_true",
                        help="Run all four 50 s cases with the installed solver (experimental)")
    args = parser.parse_args()
    if not args.study:
        build_model(0, final_time=0.05).export("model.femorax.h5")
        raise SystemExit(0)

    from rotated_two_pile_bent_postprocess import (
        DEFAULT_EXPERIMENT, extract_reduced_results, generate_validation_plots,
    )

    # --8<-- [start:run]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    study = Path(tempfile.mkdtemp(prefix="study-", dir=OUTPUT))
    print(f"Saving results in {study}", flush=True)
    for angle in ANGLES:
        model = build_model(angle)
        model.run(threads=8, output_dir=study / f"angle_{angle:03d}")
    # --8<-- [end:run]

    # --8<-- [start:compare]
    numerical = extract_reduced_results(
        study, motions_dir() / MOTION_FILE, study / "rotated_bent_numerical.h5",
    )
    generate_validation_plots(numerical, DEFAULT_EXPERIMENT, study / "plots")
    # --8<-- [end:compare]
