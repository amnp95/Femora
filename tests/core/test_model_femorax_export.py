# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

import inspect

import femora.components.element.std_brick  # noqa: F401
import femora.components.material.nd  # noqa: F401
import h5py
import numpy as np
import pytest

from femora.core.model import Model
from femora.io.model_file import SCHEMA_VERSION, ModelFile


def _column(tmp_path, start_node=1, start_ele=1):
    """A 1 x 1 x 2 elastic column with every exported part of a site-response model."""
    model = Model(model_name="femorax_export_test", model_path=str(tmp_path))
    model.set_nodetag_start(start_node)
    model.set_eletag_start(start_ele)
    soil = model.material.nd.elastic_isotropic(user_name="soil", E=1.0e5, nu=0.3, rho=2.0)
    brick = model.element.brick.std(ndof=3, material=soil, b3=-19.62, lumped=True)
    damping = model.damping.rayleigh(alphaM=0.5, betaK=1.0e-3, user_name="soil_damping")
    region = model.region.element(user_name="soil_region", damping=damping)
    model.meshpart.volume.uniform_rectangular_grid(
        user_name="column",
        element=brick,
        region=region,
        x_min=0.0,
        x_max=1.0,
        y_min=0.0,
        y_max=1.0,
        z_min=-2.0,
        z_max=0.0,
        nx=1,
        ny=1,
        nz=2,
    )
    model.assembler.create_section(meshparts=["column"], num_partitions=0, merge_points=True)
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    model.constraint.sp.fix_macro_z_min(dofs=[1, 1, 1], tol=1.0e-6)
    model.constraint.mp.laminar_boundary(bounds=(-2.0 + 0.1, 0.0), dofs=[1, 2], direction=3)

    series = model.time_series.path(dt=0.01, values=[0.0, 1.0, 0.0], factor=9.81)
    shaking = model.pattern.uniform_excitation(dof=1, time_series=series)
    fields = model.recorder.vtkhdf(
        file_base_name="column.vtkhdf", resp_types=["disp", "accel"], delta_t=0.01
    )
    top = model.recorder.node(
        file_name="top.out", node_range=[1, 4], dofs=[1, 3], resp_type="disp", time=True
    )

    analysis = model.analysis.transient(
        name="shaking",
        constraint_handler=model.analysis.constraint.transformation(),
        numberer=model.analysis.numberer.rcm(),
        system=model.analysis.system.bandgeneral(),
        algorithm=model.analysis.algorithm.modifiednewton(factor_once=True),
        test=model.analysis.test.normdispincr(tol=1.0e-6, max_iter=10),
        integrator=model.analysis.integrator.newmark(gamma=0.5, beta=0.25),
        dt=0.01,
        final_time=0.03,
        max_retries=1,
        num_sublevels=2,
        num_substeps=2,
    )
    model.process.add_step(shaking, "Apply the shaking")
    model.process.add_step(fields, "Record fields")
    model.process.add_step(top, "Record the top")
    model.process.add_step(model.actions.set_time(0.0), "Reset pseudo-time")
    model.process.add_step(model.actions.load_const())
    model.process.add_step(analysis, "Run")
    return model


def test_export_helpers_live_in_io_modules():
    from femora.io.export_model import export_model
    from femora.io.model_file import ModelFileGroup

    assert export_model.__module__ == "femora.io.export_model"
    assert ModelFileGroup.__module__ == "femora.io.model_file"


def test_model_export_is_thin_wrapper():
    source = inspect.getsource(Model.export)
    assert "from femora.io.export_model import export_model" in source
    assert "h5py" not in source


def test_export_requires_filename_or_model_metadata():
    with pytest.raises(ValueError, match="Either provide a filename or set model_name and model_path"):
        Model().export()


def test_export_requires_assembled_mesh(tmp_path):
    with pytest.raises(ValueError, match="No mesh found"):
        Model().export(str(tmp_path / "model.femorax.h5"))


def test_export_writes_the_model_with_tcl_tags(tmp_path):
    model = _column(tmp_path, start_node=101, start_ele=7)
    assert model.export() is True
    with h5py.File(tmp_path / "femorax_export_test.femorax.h5", "r") as f:
        assert list(f.attrs["schema_version"]) == list(SCHEMA_VERSION)
        assert f.attrs["ndm"] == 3
        nodes = f["nodes"]
        assert nodes["tags"].dtype == np.int32
        assert list(nodes["tags"][()]) == list(range(101, 113))
        assert np.allclose(nodes["coords"][()], model.assembled_mesh.points)
        assert set(nodes["ndf"][()]) == {3}

        material = f["materials/nd/1"]
        assert material.attrs["type"] == "ElasticIsotropic"
        assert material.attrs["E"] == 1.0e5
        assert material.attrs["femora_name"] == "soil"

        group = f["elements/000000"]
        assert group.attrs["type"] == "stdBrick"
        assert group.attrs["material"] == 1
        assert group.attrs["lumped"] == 1
        assert list(group.attrs["body_force"]) == [0.0, 0.0, -19.62]
        assert list(group["tags"][()]) == [7, 8]
        connectivity = group["connectivity"][()]
        assert connectivity.shape == (2, 8)
        assert connectivity.min() >= 101 and connectivity.max() <= 112

        rayleigh = f["damping/rayleigh/000000"]
        assert rayleigh.attrs["alphaM"] == 0.5
        assert rayleigh.attrs["betaK"] == 1.0e-3
        assert list(rayleigh["elements"][()]) == [7, 8]

        series = f["time_series/1"]
        assert series.attrs["type"] == "Path"
        assert series.attrs["factor"] == 9.81
        assert list(series["values"][()]) == [0.0, 1.0, 0.0]

        pattern = f["patterns/1"]
        assert pattern.attrs["type"] == "UniformExcitation"
        assert pattern.attrs["accel"] == 1
        assert "factor" not in pattern.attrs and "vel0" not in pattern.attrs

        fields = f["recorders/1"]
        assert fields.attrs["type"] == "VTKHDF"
        assert fields.attrs["file"] == "column$pid.vtkhdf"
        assert fields.attrs["responses"] == "disp accel"
        top = f["recorders/2"]
        assert list(top["nodes"][()]) == [1, 2, 3, 4]
        assert list(top["dofs"][()]) == [1, 3]

        kinds = [f["process"][name].attrs["kind"] for name in sorted(f["process"])]
        assert kinds == ["pattern", "recorder", "recorder", "set_time", "load_const", "analysis"]
        assert f["process/000001"].attrs["name"] == "1"
        assert "label" not in f["process/000004"].attrs
        step = f["process/000005"]
        assert step.attrs["label"] == "Run"
        assert step.attrs["integrator"] == "Newmark"
        assert "newmark_form" not in step.attrs
        assert step.attrs["algorithm"] == "ModifiedNewton"
        assert step.attrs["modified_newton_factor_once"] == 1
        assert step.attrs["test_type"] == "NormDispIncr"
        assert step.attrs["final_time"] == 0.03
        assert "num_steps" not in step.attrs
        assert step.attrs["num_substeps"] == 2
        assert step.attrs["numberer"] == "RCM"
        assert step.attrs["system"] == "BandGeneral"


def test_fixed_and_tied_dofs_follow_the_tcl_rules(tmp_path):
    model = _column(tmp_path)
    model.export(str(tmp_path / "model.femorax.h5"))
    points = model.assembled_mesh.points
    base = np.flatnonzero(np.abs(points[:, 2] - points[:, 2].min()) <= 1.0e-6) + 1
    with h5py.File(tmp_path / "model.femorax.h5", "r") as f:
        fix = f["constraints/sp/fix"]
        assert sorted(zip(fix["node"][()], fix["dof"][()])) == sorted(
            (int(node), dof) for node in base for dof in (1, 2, 3)
        )
        tied = f["constraints/mp/equal_dof"]
        rows = list(zip(tied["retained"][()], tied["constrained"][()], tied["dof"][()]))
    expected = [row for constraint in model.constraint.mp for row in constraint.tied_dofs()]
    assert rows == expected
    assert {dof for _, _, dof in rows} == {1, 2}


def test_path_series_files_are_stored_in_the_model_file(tmp_path):
    model = _column(tmp_path)
    (tmp_path / "motion.acc").write_text("0.0 0.5\n1.0\n", encoding="utf-8")
    (tmp_path / "motion.time").write_text("0.0\n0.1 0.3\n", encoding="utf-8")
    model.time_series.path(
        filePath=str(tmp_path / "motion.acc"),
        fileTime=str(tmp_path / "motion.time"),
    )
    model.export(str(tmp_path / "model.femorax.h5"))
    with h5py.File(tmp_path / "model.femorax.h5", "r") as f:
        series = f["time_series/2"]
        assert list(series["values"][()]) == [0.0, 0.5, 1.0]
        assert list(series["time"][()]) == [0.0, 0.1, 0.3]
        assert "dt" not in series.attrs


def test_unsupported_component_raises_and_leaves_no_file(tmp_path):
    model = _column(tmp_path)
    model.material.uniaxial.elastic(user_name="steel", E=200.0e6)
    target = tmp_path / "model.femorax.h5"
    with pytest.raises(NotImplementedError, match="export_to_tcl"):
        model.export(str(target))
    assert not target.exists()


def test_options_the_model_file_cannot_express_are_refused(tmp_path):
    model = _column(tmp_path)
    model.process.add_step(
        model.analysis.static(
            name="push",
            constraint_handler=model.analysis.constraint.plain(),
            numberer=model.analysis.numberer.plain(),
            system=model.analysis.system.bandgeneral(),
            algorithm=model.analysis.algorithm.newton(initial=True),
            test=model.analysis.test.normunbalance(tol=1.0e-6, max_iter=10),
            integrator=model.analysis.integrator.loadcontrol(incr=0.1),
            num_steps=10,
        )
    )
    with pytest.raises(ValueError, match="-initial"):
        model.export(str(tmp_path / "model.femorax.h5"))


def test_model_file_attribute_types(tmp_path):
    with ModelFile(str(tmp_path / "types.h5")) as out:
        group = out.group("a/b", flag=True, count=3, value=1.0, name="x", skipped=None)
        group.attributes(vector=[1.0, 2.0], tags=[1, 2])
        group.dataset("ints", [1, 2, 3], "int32")
        group.dataset("reals", [[1.0, 2.0]], "float64")
        assert group.path == "/a/b"
        with pytest.raises(ValueError, match="int32"):
            group.attributes(big=2**40)
        with pytest.raises(ValueError, match="Unsupported dataset type"):
            group.dataset("bad", [1], "int64")
        with pytest.raises(TypeError, match="unsupported type"):
            group.attributes(bad={"a": 1})
    with h5py.File(tmp_path / "types.h5", "r") as f:
        attrs = f["a/b"].attrs
        assert attrs["flag"].dtype == np.uint8
        assert attrs["count"].dtype == np.int32
        assert attrs["value"].dtype == np.float64
        assert attrs["vector"].dtype == np.float64
        assert attrs["tags"].dtype == np.int32
        assert "skipped" not in attrs
        assert f["a/b/ints"].dtype == np.int32
        assert f["a/b/reals"].shape == (1, 2)
