# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

# femora-postprocess: examples/soil_structure_interaction/rotated_two_pile_bent_postprocess.py

# %% [markdown]
# # Rotated Two-Pile Bent under Uniform Excitation
#
# Two hollow fiber-section piles (x = +/-3.809 m) support a solid aluminum cap,
# embedded in a 30 m by 30 m nonlinear soil domain. The upper 1 m of each pile
# is intentionally uncoupled from the soil, matching the validation model.
# A staged base acceleration record excites the whole model uniformly in
# global x. The piles-plus-cap assembly is rotated about global z by
# 0, 30, 60, or 90 degrees; each angle is an independent case.

# %%
"""Rotated two-pile bent: run the four angles with FemoraX; with an optional OpenSees workflow on TACC.

Each angle settles the soil, installs the piles and cap, balances them, and
shakes the bent. Importing this module runs no simulation.
"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import femora as fm
import numpy as np
from femora import Model
from femora.utils.paths import motions_dir


ANGLES = (0, 30, 60, 90)
MOTION_FILE = "CFG2_ax_base_02g_avg.acc"
POSTPROCESS = "rotated_two_pile_bent_postprocess.py"
EXPERIMENT_FILE = "selected_experiment_processed.h5"
OUTPUT = Path("example_outputs/rotated_two_pile_bent")
RANKS_PER_CASE = 33  # OpenSees route: 1 structural + 32 soil partitions


def build_model(angle_degrees, final_time=50.0, opensees=False, motion_file=None):
    """Build one orientation with the same global shaking direction.

    Args:
        angle_degrees: Bent orientation in degrees (0, 30, 60 or 90).
        final_time: Duration of the recorded motion to simulate in seconds.
        opensees: Build for the OpenSees route: the bent stands from the start,
            since OpenSees cannot activate elements yet, the piles' masses sit
            on their nodes, and the stages carry the OpenSees procedures.
        motion_file: Base acceleration record in g. Defaults to Femora's copy.

    Returns:
        A model ready for ``model.run()`` (FemoraX) or ``model.export_to_tcl()``
        (OpenSees, with ``opensees=True``).

    Raises:
        ValueError: If the angle is not supported or the record is not the
            expected 4096 finite samples.
    """
    if angle_degrees not in ANGLES:
        raise ValueError("Choose 0, 30, 60 or 90 degrees.")
    # --8<-- [start:setup]
    # The thesis input is in g; the model below uses m, N, kg, and s.
    gravity = 9.81
    model = Model(model_name="rotated_two_pile_bent")
    model.clear_model()
    # --8<-- [end:setup]

    #########################################################################
    # soil definition
    #########################################################################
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

    # ########################################################################
    # piles
    # ########################################################################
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
    # FemoraX lumps each beam's mass, rotary inertia included, from its mass per
    # length: aluminum below the ground, 0.909 tonne/m above it. OpenSees' beams
    # have no rotary inertia, which its explicit stage needs, so the OpenSees
    # route keeps the earlier nodal masses of the line mesh parts instead.
    embedded_pile = model.element.beam.disp(
        ndof=6, section=pile_section, transformation=transformation,
        numIntgrPts=5, massDens=0.0 if opensees else aluminum_density * pile_area,
    )
    upper_pile = model.element.beam.disp(
        ndof=6, section=pile_section, transformation=transformation,
        numIntgrPts=5, massDens=0.0 if opensees else 909.0,
    )
    embedded_density = aluminum_density if opensees else None
    upper_density = 909.0 / pile_area if opensees else None
    structure_damping = model.damping.uniform(
        dampingRatio=0.07, freql=2.2, freq2=15.0,
    )
    structure_region = model.region.element(damping=structure_damping)
    left_soil = model.meshpart.line.single_line(
        user_name="pile_left_soil", element=embedded_pile, region=structure_region,
        x0=-3.809, y0=0.0, z0=-14.3, x1=-3.809, y1=0.0, z1=0.0,
        number_of_lines=19, density=embedded_density,
    )
    left_free = model.meshpart.line.single_line(
        user_name="pile_left_free", element=upper_pile, region=structure_region,
        x0=-3.809, y0=0.0, z0=0.0, x1=-3.809, y1=0.0, z1=cap_base_z,
        number_of_lines=6, density=upper_density,
    )
    left_cap = model.meshpart.line.single_line(
        user_name="pile_left_cap", element=upper_pile, region=structure_region,
        x0=-3.809, y0=0.0, z0=cap_base_z, x1=-3.809, y1=0.0, z1=5.6,
        number_of_lines=2, density=upper_density,
    )

    # The right pile has the same three segments on the other side of the cap.
    right_soil = model.meshpart.line.single_line(
        user_name="pile_right_soil", element=embedded_pile, region=structure_region,
        x0=3.809, y0=0.0, z0=-14.3, x1=3.809, y1=0.0, z1=0.0,
        number_of_lines=19, density=embedded_density,
    )
    right_free = model.meshpart.line.single_line(
        user_name="pile_right_free", element=upper_pile, region=structure_region,
        x0=3.809, y0=0.0, z0=0.0, x1=3.809, y1=0.0, z1=cap_base_z,
        number_of_lines=6, density=upper_density,
    )
    right_cap = model.meshpart.line.single_line(
        user_name="pile_right_cap", element=upper_pile, region=structure_region,
        x0=3.809, y0=0.0, z0=cap_base_z, x1=3.809, y1=0.0, z1=5.6,
        number_of_lines=2, density=upper_density,
    )
    # --8<-- [end:piles]

    #########################################################################
    # cap
    #########################################################################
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
    structure = [left_soil, left_free, left_cap, right_soil, right_free, right_cap, cap_part]
    for part in structure:
        part.transform.rotate_z(angle=angle_degrees)
    # --8<-- [end:cap]

    #########################################################################
    # interfaces
    #########################################################################
    # --8<-- [start:interfaces]
    # The thesis interface diameter is 1.181 m, larger than the physical pile diameter.
    interface_radius = 1.181 / 2.0
    # Only the two deeper soil grids transfer force to the piles; the top 1 m does not.
    # FemoraX holds each tie exactly; OpenSees enforces it with the penalty.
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

    # The partitions serve OpenSeesMP only; FemoraX cuts the model itself.
    model.assembler.create_section(
        meshparts=[
            "pile_left_soil", "pile_left_free", "pile_left_cap",
            "pile_right_soil", "pile_right_free", "pile_right_cap", "cap",
        ],
        num_partitions=1,
        partition_algorithm="kd-tree",
        merge_points=True,
    )
    model.assembler.create_section(
        meshparts=["soil_grid_1", "soil_grid_2", "soil_grid_3"],
        num_partitions=RANKS_PER_CASE - 1,
        partition_algorithm="kd-tree",
        merge_points=True,
    )
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    model.constraint.mp.laminar_boundary(dofs=[1, 2, 3], bounds=(-27.9, 0.0), direction=3)
    model.constraint.sp.fix_macro_z_min(dofs=[1, 1, 1], tol=1.0e-3)
    # --8<-- [end:interfaces]

    #########################################################################
    # excitation
    #########################################################################
    # --8<-- [start:excitation]
    record = Path(motion_file) if motion_file else motions_dir() / MOTION_FILE
    samples = np.loadtxt(record)
    if samples.shape != (4096,) or not np.isfinite(samples).all():
        raise ValueError(f"Expected 4096 finite acceleration samples in {record}")
    motion = model.time_series.path(
        dt=0.0127, filePath=str(record.resolve()), factor=gravity,
    )
    excitation = model.pattern.uniform_excitation(dof=1, time_series=motion)
    # --8<-- [end:excitation]

    #########################################################################
    # recorders
    #########################################################################
    # --8<-- [start:recorders]
    response = model.recorder.vtkhdf(
        name="response", file_base_name="response.vtkhdf",
        resp_types=["disp", "vel", "accel"], delta_t=0.02,
    )
    # The structural region holds the piles and the cap; the postprocessor keeps the beams.
    forces = model.recorder.vtkhdf(
        name="forces", file_base_name="forces.vtkhdf", region=structure_region,
        resp_types=["force3D"], delta_t=0.01,
    )
    # --8<-- [end:recorders]

    #########################################################################
    # stages
    #########################################################################
    # --8<-- [start:analysis]
    # FemoraX shakes explicitly at 0.9 of its stable step. The OpenSees route keeps
    # its earlier explicit procedure at a fixed step below its stable one, with no
    # retries: an explicit step has no iterations to fail.
    explicit_dt = 4.0e-5
    opensees_shake = model.analysis.transient(
        name="dynamic",
        constraint_handler=model.analysis.constraint.transformation(),
        numberer=model.analysis.numberer.parallelplain(),
        system=model.analysis.system.mpidiagonal(),
        test=model.analysis.test.normdispincr(tol=1e-8, max_iter=1),
        algorithm=model.analysis.algorithm.linear(),
        integrator=model.analysis.integrator.explicitdifference(),
        dt=explicit_dt, num_steps=round(final_time / explicit_dt),
        max_retries=0, initialize=True,
    )
    shake = model.analysis.dynamic(final_time=final_time, opensees=[opensees_shake])
    if opensees:
        model.process.add_step(_opensees_gravity(model), "Settle soil and bent")
    else:
        # The first action on these elements is activation, so they start inactive.
        model.process.add_step(model.analysis.gravity(plastic=False), "Settle soil")
        model.process.add_step(model.actions.activate(meshparts=structure), "Install piles and cap")
        model.process.add_step(model.analysis.gravity(), "Balance soil and bent")
    model.process.add_step(excitation, "Apply the horizontal base motion")
    model.process.add_step(response, "Record the soil and structure")
    model.process.add_step(forces, "Record pile end forces")
    model.process.add_step(shake, "Shake the bent")
    # --8<-- [end:analysis]
    return model


# --8<-- [start:opensees-gravity]
def _opensees_gravity(model):
    """Return the gravity stage with the OpenSees route's transient procedure.

    Args:
        model: The model the stage belongs to.

    Returns:
        A gravity stage whose OpenSees Tcl settles the soil and bent elastically,
        switches the soil to its own law, settles again, and resets the clock.
    """
    settings = dict(
        constraint_handler=model.analysis.constraint.transformation(),
        numberer=model.analysis.numberer.parallelrcm(),
        system=model.analysis.system.mumps(icntl14=400, icntl7=7),
        test=model.analysis.test.energyincr(tol=1.0e-3, max_iter=20, print_flag=2),
        algorithm=model.analysis.algorithm.modifiednewton(factor_once=True),
        integrator=model.analysis.integrator.newmark(gamma=0.6, beta=0.3025),
    )
    elastic = model.analysis.transient(
        name="gravity_elastic", num_steps=100, dt=1.0, **settings,
    )
    plastic = model.analysis.transient(
        name="gravity_plastic", num_steps=500, dt_min=0.001, dt_max=0.1, **settings,
    )
    return model.analysis.gravity(opensees=[
        model.actions.update_material_stage_to_elastic(),
        elastic,
        model.actions.update_material_stage_to_plastic(),
        plastic,
        model.actions.set_time(0.0),
    ])
# --8<-- [end:opensees-gravity]


# --8<-- [start:run]
def run_case(angle_degrees, root=OUTPUT, final_time=50.0):
    """Run one orientation with FemoraX on this computer.

    Args:
        angle_degrees: Bent orientation in degrees (0, 30, 60 or 90).
        root: Parent folder of the cases; each angle gets ``angle_<NNN>``.
        final_time: Duration of the recorded motion to simulate in seconds.

    Returns:
        The run's results description from ``model.run()``.
    """
    model = build_model(angle_degrees, final_time=final_time)
    return model.run(output_dir=Path(root) / f"angle_{angle_degrees:03d}")
# --8<-- [end:run]


def build_case(context, angle_degrees=0):
    """Export one orientation's OpenSees Tcl for the TACC workflow.

    Args:
        context: Workflow task context; its output folder receives the case.
        angle_degrees: Bent orientation in degrees (0, 30, 60 or 90).

    Returns:
        Path of the exported ``model.tcl``.

    Raises:
        FileNotFoundError: If the staged base motion is missing.
    """
    motion = (Path(context.workspace) / "motions" / MOTION_FILE).resolve()
    if not motion.is_file():
        raise FileNotFoundError(f"Missing staged base motion: {motion}")
    case_dir = Path(context.output_dir).resolve()
    case_dir.mkdir(parents=True, exist_ok=True)
    model = build_model(angle_degrees, opensees=True, motion_file=motion)
    model.set_model_info(model_path=str(case_dir))
    model.set_results_folder((case_dir / "results").as_posix())
    tcl_file = case_dir / "model.tcl"
    model.export_to_tcl(filename=str(tcl_file), progress_callback=lambda *_: None)
    return tcl_file


def postprocess_results(context):
    """Reduce the workflow's four cases and plot them against the experiment.

    Args:
        context: Workflow task context with the staged postprocessor and inputs.

    Returns:
        The paths of the validation figures.
    """
    spec = importlib.util.spec_from_file_location(
        "rotated_postprocess", context.workspace / POSTPROCESS
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    output = Path(context.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    numerical = module.extract_reduced_results(
        context.workspace / "build",
        context.workspace / "motions" / MOTION_FILE,
        output / "rotated_bent_numerical.h5",
    )
    return module.generate_validation_plots(
        numerical, context.workspace / EXPERIMENT_FILE, output
    )


# --8<-- [start:workflow]
def build_workflow():
    """Build the four OpenSees cases sequentially, then solve them in parallel.

    Returns:
        The OpenSees workflow of the four angles and their postprocessing.
    """
    workflow = fm.Workflow("rotated-two-pile-bent")
    workflow.add(
        "build",
        tasks=[
            fm.tasks.Python(f"angle_{angle:03d}", build_case, kwargs={"angle_degrees": angle})
            for angle in ANGLES
        ],
    )
    workflow.add(
        "solve",
        parallel=True,
        tasks=[
            fm.tasks.OpenSees(
                f"angle_{angle:03d}", f"build/angle_{angle:03d}/model.tcl", ranks=RANKS_PER_CASE,
            )
            for angle in ANGLES
        ],
    )
    workflow.add(
        "postprocess", tasks=[fm.tasks.Python("responses", postprocess_results)]
    )
    workflow.outputs(
        "postprocess/responses/*",
        "**/stdout.log",
        "build/*/model.tcl",
        "motions/**/*",
        "solve/**/*",
    )
    return workflow
# --8<-- [end:workflow]


# --8<-- [start:submission]
def submit_opensees_workflow():
    """Submit the four OpenSees cases and their postprocessing to TACC.

    Returns:
        The submitted job.
    """
    job = fm.submit(
        function=build_workflow,
        platform="tacc",
        settings={
            "app_id": "amnp95-femora-workflow-stampede3",
            "system": "stampede3",
            "queue": "skx",
            "allocation": "DesignSafe-SimCenter",
            "nodes": 3,
            "cores_per_node": 48,
            "minutes": 2880,
        },
        files={
            POSTPROCESS: Path(__file__).with_name(POSTPROCESS),
            EXPERIMENT_FILE: (
                Path(__file__).resolve().parents[1]
                / "inputs/validation/rotated_two_pile_bent"
                / EXPERIMENT_FILE
            ),
            f"motions/{MOTION_FILE}": motions_dir() / MOTION_FILE,
        },
    )
    print(f"Job UUID: {job.id}")
    return job
# --8<-- [end:submission]


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--opensees", action="store_true",
                        help="Submit the OpenSees workflow to TACC instead of running FemoraX here")
    args = parser.parse_args()
    if args.opensees:
        submit_opensees_workflow()
    else:
        from rotated_two_pile_bent_postprocess import (
            DEFAULT_EXPERIMENT, extract_reduced_results, generate_validation_plots,
        )

        # --8<-- [start:run-all]
        for angle in ANGLES:
            run_case(angle)
        numerical = extract_reduced_results(
            OUTPUT, motions_dir() / MOTION_FILE, OUTPUT / "rotated_bent_numerical.h5",
        )
        generate_validation_plots(numerical, DEFAULT_EXPERIMENT, OUTPUT / "plots")
        # --8<-- [end:run-all]
