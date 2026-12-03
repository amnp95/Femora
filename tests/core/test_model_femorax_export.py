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
    model.transformation.transformation2d(transf_type="Linear")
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


def _frame(tmp_path):
    """A one-storey braced frame with every exported part of a building model."""
    from femora.components.element.force_beam_column import ForceBeamColumnElement
    from femora.tools.buildings import SteelConcentricallyBracedFrame3D

    model = Model(model_name="femorax_frame_test", model_path=str(tmp_path))
    steel = model.material.uniaxial.steel01(user_name="steel", Fy=345.0e3, E0=200.0e6, b=0.01)
    building = SteelConcentricallyBracedFrame3D(
        num_stories=1,
        x_bays=[6.0],
        y_bays=[6.0],
        story_heights=[4.0],
        floor_masses=[100.0],
        column_sections="W14X90",
        beam_sections="W18X35",
        brace_sections="HSS8X8X3/8",
    )
    building.build(model=model, material=steel, G=76.9e6, material_density=7.85)
    model.assembler.create_section(meshparts=[building.name_prefix], num_partitions=1)
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    building.apply_fixed_base(model)
    building.create_rigid_diaphragms(model, verbose=False)
    model.constraint.mp.rigid_link(type_str="bar", master_node=1, slave_nodes=[2])

    elastic = model.section.beam.elastic(
        user_name="elastic", E=200.0e6, A=0.01, Iz=1.0e-4, Iy=2.0e-4, G=77.0e6, J=3.0e-4
    )
    shear = model.material.uniaxial.elastic(user_name="shear", E=1.0e5)
    model.section.composite.aggregator(
        user_name="sheared", materials={"Vy": shear, "Vz": shear}, base_section=elastic
    )
    model.section.composite.parallel(user_name="jacketed", sections=[elastic, elastic])

    definitions = np.asarray(model.assembled_mesh.cell_data["ElementTag"])
    beams = [
        model.get_start_ele_tag() + cell
        for cell, definition in enumerate(definitions)
        if isinstance(model.element.get(int(definition)), ForceBeamColumnElement)
    ]
    gravity = building.create_gravity_pattern(model, g=9.81)
    gravity.add_load.element(kind="beamUniform", ele_tags=[beams[0]], params={"Wy": -2.0, "Wz": 0.5})
    gravity.add_load.element(kind="beamPoint", ele_range=(beams[1], beams[2]), params={"Py": -3.0, "xL": 0.25})
    static = model.analysis.static(
        name="gravity",
        constraint_handler=model.analysis.constraint.transformation(),
        numberer=model.analysis.numberer.rcm(),
        system=model.analysis.system.bandgeneral(),
        algorithm=model.analysis.algorithm.newton(),
        test=model.analysis.test.energyincr(tol=1.0e-8, max_iter=30),
        integrator=model.analysis.integrator.loadcontrol(incr=0),
        num_steps=1,
    )
    model.process.add_step(gravity, "Apply floor gravity")
    model.process.add_step(static)
    model.process.add_step(model.actions.remove_recorders())
    return model, beams, static


def test_export_writes_a_building(tmp_path):
    from femora.components.element.ghost_node import GhostNodeElement

    model, beams, _ = _frame(tmp_path)
    assert model.export() is True
    mesh = model.assembled_mesh
    definitions = np.asarray(mesh.cell_data["ElementTag"])
    ghosts = [i for i, t in enumerate(definitions) if isinstance(model.element.get(int(t)), GhostNodeElement)]
    with h5py.File(tmp_path / "femorax_frame_test.femorax.h5", "r") as f:
        assert "nd" in f["materials"] and len(f["materials/nd"]) == 0
        steel = f["materials/uniaxial/1"]
        assert steel.attrs["type"] == "Steel01"
        assert steel.attrs["fy"] == 345.0e3 and "a1" not in steel.attrs
        assert f["materials/uniaxial/2"].attrs["type"] == "Elastic"

        types = {f["sections"][name].attrs["type"] for name in f["sections"]}
        assert types == {"Fiber", "Elastic", "Aggregator", "Parallel"}
        fiber = next(f["sections"][n] for n in f["sections"] if f["sections"][n].attrs["type"] == "Fiber")
        assert fiber["fibers"].shape[1] == 3
        assert len(fiber["fiber_materials"]) == len(fiber["fibers"])
        aggregator = next(f["sections"][n] for n in f["sections"] if f["sections"][n].attrs["type"] == "Aggregator")
        assert list(aggregator["responses"][()]) == [3, 5]
        parallel = next(f["sections"][n] for n in f["sections"] if f["sections"][n].attrs["type"] == "Parallel")
        assert len(parallel["sections"]) == 2

        transformation = f["transformations"][next(iter(f["transformations"]))]
        assert transformation.attrs["type"] == "Linear"
        assert transformation.attrs["vecxz"].shape == (3,)

        groups = [f["elements"][name] for name in f["elements"]]
        assert {g.attrs["type"] for g in groups} == {"forceBeamColumn", "trussSection"}
        tags = np.concatenate([g["tags"][()] for g in groups])
        assert len(tags) == mesh.n_cells - len(ghosts)
        assert not set(model.get_start_ele_tag() + np.array(ghosts)) & set(tags)
        beam = next(g for g in groups if g.attrs["type"] == "forceBeamColumn")
        assert beam.attrs["max_iterations"] >= 1 and beam["connectivity"].shape[1] == 2

        diaphragms = f["constraints/mp/rigid_diaphragm"]
        assert len(diaphragms) == 4
        assert {int(diaphragms[n].attrs["perp"]) for n in diaphragms} == {3}
        link = f["constraints/mp/rigid_link"]
        assert list(link["type"][()]) == [2]

        pattern = f["patterns/1"]
        assert pattern.attrs["type"] == "Plain" and "factor" not in pattern.attrs
        assert set(pattern["dof"][()]) == {3}
        uniform = pattern["element_loads/000000"]
        assert uniform.attrs["type"] == "beamUniform"
        assert list(uniform["elements"][()]) == [beams[0]]
        assert uniform.attrs["Wz"] == 0.5 and "Wx" not in uniform.attrs
        point = pattern["element_loads/000001"]
        assert list(point["elements"][()]) == list(range(beams[1], beams[2] + 1))

        kinds = [f["process"][name].attrs["kind"] for name in sorted(f["process"])]
        assert kinds == ["pattern", "analysis"]


def test_fibers_are_cut_as_opensees_cuts_them():
    import math

    import femora.components.section.fiber  # noqa: F401

    model = Model()
    steel = model.material.uniaxial.elastic(user_name="steel", E=200.0e6)
    section = model.section.fiber.section(user_name="cut", GJ=1.0)
    section.add_fiber(y_loc=0.1, z_loc=-0.2, area=3.0e-4, material=steel)
    section.add_rectangular_patch(
        material=steel, num_subdiv_y=4, num_subdiv_z=3, y1=-0.3, z1=-0.2, y2=0.5, z2=0.4
    )
    section.add_circular_patch(
        material=steel, num_subdiv_circ=12, num_subdiv_rad=2, y_center=0.0, z_center=0.0, int_rad=0.1, ext_rad=0.5
    )
    section.add_straight_layer(
        material=steel, num_fibers=5, area_per_fiber=2.0e-4, y1=-0.2, z1=-0.1, y2=0.2, z2=-0.1
    )
    section.add_circular_layer(
        material=steel, num_fibers=8, area_per_fiber=1.0e-4, y_center=0.0, z_center=0.0, radius=0.4
    )
    fibers = np.array([fiber[:3] for fiber in section._model_file_fibers()])
    assert len(fibers) == 1 + 12 + 24 + 5 + 8
    assert list(fibers[0]) == [0.1, -0.2, 3.0e-4]
    rect = fibers[1:13]
    assert np.isclose(rect[:, 2].sum(), 0.8 * 0.6)
    assert np.allclose([rect[0, 0], rect[0, 1]], [-0.2, -0.1])
    assert np.isclose((rect[:, 0] * rect[:, 2]).sum() / rect[:, 2].sum(), 0.1)
    circle = fibers[13:37]
    assert np.isclose(circle[:, 2].sum(), math.pi * (0.5**2 - 0.1**2))
    assert np.allclose(circle[:, :2].mean(axis=0), 0.0)
    layer = fibers[37:42]
    assert list(layer[0, :2]) == [-0.2, -0.1] and list(layer[-1, :2]) == [0.2, -0.1]
    ring = fibers[42:]
    angles = np.degrees(np.arctan2(ring[:, 1], ring[:, 0])) % 360.0
    assert np.allclose(angles, np.arange(8) * 45.0)


def test_structural_values_the_model_file_cannot_express_are_refused(tmp_path):
    model, _, _ = _frame(tmp_path)
    model.section.beam.elastic(user_name="planar", E=200.0e6, A=0.01, Iz=1.0e-4)
    with pytest.raises(ValueError, match="Iy, G and J"):
        model.export(str(tmp_path / "planar.femorax.h5"))

    model, _, _ = _frame(tmp_path)
    model.section.fiber.section(user_name="no_torsion")
    with pytest.raises(ValueError, match="no GJ"):
        model.export(str(tmp_path / "torsion.femorax.h5"))

    model, _, static = _frame(tmp_path)
    model.process.add_step(static)
    with pytest.raises(NotImplementedError, match="RemoveRecordersAction"):
        model.export(str(tmp_path / "recorders.femorax.h5"))
