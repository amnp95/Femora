# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

import femora.components.element.std_brick  # noqa: F401
import femora.components.material.nd  # noqa: F401
import h5py
import numpy as np
import pytest

from femora.components.analysis.analysis import Analysis
from femora.components.analysis.stages import DynamicStage, GravityStage, StaticStage
from femora.core.model import Model


def _column(tmp_path, partitions=0):
    """A 1 x 1 x 2 column of a stage-capable soil, assembled, with a base record."""
    model = Model(model_name="purpose_stages", model_path=str(tmp_path))
    soil = model.material.nd.pressure_depend_multi_yield(
        user_name="sand", nd=3, rho=2.0, refShearModul=9.0e4, refBulkModul=2.2e5,
        frictionAng=31.0, peakShearStra=0.1, refPress=80.0, pressDependCoe=0.5,
        PTAng=26.0, contrac=0.21, dilat1=0.0, dilat2=0.0,
        liquefac1=10.0, liquefac2=0.02, liquefac3=1.0,
    )
    brick = model.element.brick.std(ndof=3, material=soil, b3=-19.62, lumped=True)
    model.meshpart.volume.uniform_rectangular_grid(
        user_name="column", element=brick, region=None,
        x_min=0.0, x_max=1.0, y_min=0.0, y_max=1.0, z_min=-2.0, z_max=0.0, nx=1, ny=1, nz=2,
    )
    model.assembler.create_section(meshparts=["column"], num_partitions=partitions, merge_points=True)
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    model.constraint.sp.fix_macro_z_min(dofs=[1, 1, 1], tol=1.0e-6)
    series = model.time_series.path(dt=0.005, values=[0.0, 1.0, 0.0], factor=9.81)
    model.pattern.uniform_excitation(dof=1, time_series=series)
    return model


def _steps(path):
    with h5py.File(path, "r") as f:
        return [dict(f["process"][key].attrs) for key in sorted(f["process"])]


def test_factories_return_unregistered_stages():
    model = Model()
    gravity = model.analysis.gravity()
    static = model.analysis.static(steps=4)
    dynamic = model.analysis.dynamic(final_time=1.0)
    assert isinstance(gravity, GravityStage) and gravity.plastic
    assert isinstance(static, StaticStage) and static.steps == 4
    assert isinstance(dynamic, DynamicStage) and dynamic.scheme == "explicit"
    assert not model.analysis.get_all()


def test_static_with_components_is_the_detailed_analysis():
    model = Model()
    analysis = model.analysis.static(
        "gravity",
        model.analysis.constraint.transformation(),
        model.analysis.numberer.rcm(),
        model.analysis.system.bandgeneral(),
        model.analysis.algorithm.newton(),
        model.analysis.test.normdispincr(tol=1e-8, max_iter=30),
        model.analysis.integrator.loadcontrol(incr=0.1),
        10,
    )
    assert isinstance(analysis, Analysis)
    assert model.analysis.get("gravity") is analysis


def test_static_refuses_partial_or_mixed_arguments():
    model = Model()
    with pytest.raises(ValueError, match="needs steps"):
        model.analysis.static()
    with pytest.raises(ValueError, match="missing: constraint_handler"):
        model.analysis.static(name="partial", steps=3)
    with pytest.raises(ValueError, match="steps must be"):
        model.analysis.static(steps=0)
    with pytest.raises(ValueError, match="solution must be"):
        model.analysis.static(steps=2, solution="direct")
    with pytest.raises(ValueError, match="tolerance must be"):
        model.analysis.static(steps=2, tolerance=0.0)
    with pytest.raises(ValueError, match="apply to the static purpose stage"):
        model.analysis.static(
            "push",
            model.analysis.constraint.transformation(),
            model.analysis.numberer.rcm(),
            model.analysis.system.bandgeneral(),
            model.analysis.algorithm.newton(),
            model.analysis.test.normdispincr(tol=1e-8, max_iter=30),
            model.analysis.integrator.loadcontrol(incr=0.1),
            10,
            tolerance=1e-6,
        )


def test_stage_arguments_are_checked():
    model = Model()
    with pytest.raises(ValueError, match="tolerance"):
        model.analysis.gravity(tolerance=1.0)
    with pytest.raises(ValueError, match="needs dt"):
        model.analysis.dynamic(final_time=1.0, scheme="implicit")
    with pytest.raises(ValueError, match="explicit scheme only"):
        model.analysis.dynamic(final_time=1.0, scheme="implicit", dt=0.01, safety=0.5)
    with pytest.raises(ValueError, match="safety"):
        model.analysis.dynamic(final_time=1.0, safety=1.5)
    with pytest.raises(ValueError, match="scheme"):
        model.analysis.dynamic(final_time=1.0, scheme="central")
    with pytest.raises(TypeError, match="to_tcl"):
        model.analysis.gravity(opensees=[object()])


def test_export_writes_the_schema_steps(tmp_path):
    model = _column(tmp_path)
    model.process.add_step(model.analysis.gravity(), "At rest")
    model.process.add_step(model.analysis.gravity(plastic=False, tolerance=1e-6), "Elastic only")
    model.process.add_step(model.analysis.static(steps=3, solution="relaxation"), "Surcharge")
    model.process.add_step(model.analysis.static(steps=2, solution="relaxation", tolerance=2e-5), "Push")
    model.process.add_step(model.actions.set_time(0.0), "Clock")
    model.process.add_step(model.analysis.dynamic(final_time=0.5, dt=0.01, safety=0.8), "Explicit")
    model.process.add_step(model.analysis.dynamic(final_time=1.0, scheme="implicit", dt=0.01), "Implicit")
    path = tmp_path / "stages.femorax.h5"
    model.export(str(path))
    steps = _steps(path)
    assert steps[0]["kind"] == "gravity" and steps[0]["plastic"] == 1 and "tolerance" not in steps[0]
    assert steps[1]["plastic"] == 0 and steps[1]["tolerance"] == pytest.approx(1e-6)
    assert steps[2]["kind"] == "static" and steps[2]["steps"] == 3 and steps[2]["solution"] == "relaxation"
    assert "tolerance" not in steps[2] and steps[3]["tolerance"] == pytest.approx(2e-5)
    assert steps[5]["kind"] == "dynamic" and steps[5]["scheme"] == "explicit"
    assert "dt" not in steps[5] and steps[5]["safety"] == pytest.approx(0.8)
    assert steps[6]["scheme"] == "implicit" and steps[6]["dt"] == pytest.approx(0.01)
    assert "safety" not in steps[6]
    with h5py.File(path, "r") as f:
        assert tuple(f.attrs["schema_version"]) >= (1, 19)


def test_default_opensees_procedures(tmp_path):
    model = _column(tmp_path)
    gravity = model.analysis.gravity().to_tcl()
    assert "algorithm ModifiedNewton -factoronce" in gravity
    assert "updateMaterialStage" in gravity and gravity.rstrip().endswith("loadConst -time 0.0")
    assert "updateMaterialStage" not in model.analysis.gravity(plastic=False).to_tcl()
    static = model.analysis.static(steps=4).to_tcl()
    assert "integrator LoadControl 0.25" in static and static.rstrip().endswith("loadConst")
    dynamic = model.analysis.dynamic(final_time=1.0).to_tcl()
    assert "integrator Newmark 0.5 0.25" in dynamic and "0.005" in dynamic
    assert "0.002" in model.analysis.dynamic(final_time=1.0, dt=0.002).to_tcl()
    assert "system Umfpack" in gravity and "numberer RCM" in gravity


def test_partitioned_models_take_mumps(tmp_path):
    model = _column(tmp_path, partitions=2)
    text = model.analysis.gravity().to_tcl()
    assert "system Mumps" in text and "numberer ParallelRCM" in text


def test_dynamic_without_a_time_step_is_refused_for_opensees():
    model = Model()
    with pytest.raises(ValueError, match="needs a time step"):
        model.analysis.dynamic(final_time=1.0).to_tcl()


def test_opensees_override_replaces_the_default(tmp_path):
    model = _column(tmp_path)
    stage = model.analysis.gravity(opensees=[model.actions.tcl("puts custom"), model.actions.load_const()])
    text = stage.to_tcl()
    assert "puts custom" in text and "loadConst" in text and "ModifiedNewton" not in text


def test_record_time_step_from_times():
    model = Model()
    series = model.time_series.path(time=[0.0, 0.01, 0.03, 0.04], values=[0.0, 1.0, 0.0, 0.0])
    model.pattern.uniform_excitation(dof=1, time_series=series)
    assert model.analysis.dynamic(final_time=1.0).record_dt() == pytest.approx(0.01)
    assert np.isclose(model.analysis.dynamic(final_time=1.0, dt=0.02).dt, 0.02)


def test_record_time_step_from_a_time_file(tmp_path):
    model = Model()
    (tmp_path / "motion.time").write_text("0.0\n0.002\n0.004\n0.005\n")
    (tmp_path / "motion.acc").write_text("0.0\n1.0\n0.0\n0.0\n")
    series = model.time_series.path(filePath=str(tmp_path / "motion.acc"), fileTime=str(tmp_path / "motion.time"))
    model.pattern.uniform_excitation(dof=1, time_series=series)
    assert model.analysis.dynamic(final_time=1.0).record_dt() == pytest.approx(0.001)
