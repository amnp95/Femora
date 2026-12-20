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


def test_a_beam_force_recorder_is_written_as_a_vtkhdf_recorder(tmp_path):
    model, _, _ = _frame(tmp_path)
    building = list(model.meshpart.get_all())  # one composite mesh part: the members, the braces and the floor masses
    members = model.recorder.beam_force(
        meshparts=building, force_type="localForce", file_prefix="members", delta_t=0.01
    )
    model.process.add_step(members, "Record the member forces")
    assert model.export() is True
    with h5py.File(tmp_path / "femorax_frame_test.femorax.h5", "r") as f:
        line_elements = np.sort(np.concatenate([g["tags"][()] for g in f["elements"].values()]))
        group = next(g for g in f["recorders"].values() if g.attrs["file"].startswith("members"))
        assert group.attrs["type"] == "VTKHDF"
        assert group.attrs["file"] == "members_localForce$pid.vtkhdf"
        assert group.attrs["responses"] == "localForce3D"
        assert group.attrs["dT"] == 0.01
        assert group["elements"].dtype == np.int32
        assert group["elements"][()].tolist() == line_elements.tolist()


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


def test_export_writes_uniform_damping_and_drm_patterns(tmp_path):
    model = _column(tmp_path)
    model.region.get("soil_region").damping = model.damping.uniform(
        dampingRatio=0.05, freql=0.1, freq2=10.0, Td=8.0
    )
    rotated = model.pattern.h5drm(
        filepath="motion.h5drm",
        factor=2.0,
        crd_scale=1.0e-3,
        distance_tolerance=1.0e-3,
        do_coordinate_transformation=1,
        transform_matrix=[0.0, 1.0, 0.0, -1.0, 0.0, 0.0, 0.0, 0.0, 1.0],
        origin=[1.0, 2.0, 3.0],
    )
    plain = model.pattern.h5drm(
        filepath="/data/motion.h5drm",
        factor=1.0,
        crd_scale=1.0,
        distance_tolerance=0.01,
        do_coordinate_transformation=0,
        transform_matrix=[1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0],
        origin=[0.0, 0.0, 0.0],
    )
    model.process.add_step(rotated)
    model.process.add_step(plain)
    model.export()
    with h5py.File(tmp_path / "femorax_export_test.femorax.h5", "r") as f:
        assert "rayleigh" not in f["damping"]
        uniform = f["damping/uniform/000000"]
        assert uniform.attrs["ratio"] == 0.05
        assert (uniform.attrs["freq1"], uniform.attrs["freq2"]) == (0.1, 10.0)
        assert uniform.attrs["deactivate_time"] == 8.0
        assert "activate_time" not in uniform.attrs and "factor_series" not in uniform.attrs
        assert "fit" not in uniform.attrs
        assert list(uniform["elements"][()]) == [1, 2]

        drm = f[f"patterns/{rotated.tag}"]
        assert drm.attrs["type"] == "H5DRM" and drm.attrs["file"] == "motion.h5drm"
        assert drm.attrs["crd_scale"] == 1.0e-3 and drm.attrs["do_coordinate_transformation"] == 1
        assert drm["transform"].shape == (3, 3) and drm["transform"][1, 0] == -1.0
        assert list(drm["origin"][()]) == [1.0, 2.0, 3.0]
        untransformed = f[f"patterns/{plain.tag}"]
        assert untransformed.attrs["do_coordinate_transformation"] == 0
        assert "transform" not in untransformed and "origin" not in untransformed


def test_uniform_damping_writes_its_fit_when_given(tmp_path):
    model = _column(tmp_path)
    damping = model.damping.uniform(dampingRatio=0.05, freql=0.1, freq2=10.0, fit="opensees")
    model.region.get("soil_region").damping = damping
    model.export()
    with h5py.File(tmp_path / "femorax_export_test.femorax.h5", "r") as f:
        assert f["damping/uniform/000000"].attrs["fit"] == "opensees"
    assert damping.to_tcl() == f"damping Uniform {damping.tag} 0.05 0.1 10.0"
    with pytest.raises(ValueError, match="fit should be"):
        model.damping.uniform(dampingRatio=0.05, freql=0.1, freq2=10.0, fit="sw4")


def test_uniform_damping_with_a_zero_ratio_writes_nothing(tmp_path):
    model = _column(tmp_path)
    model.region.get("soil_region").damping = model.damping.uniform(dampingRatio=0.0, freql=0.1, freq2=10.0)
    model.export()
    with h5py.File(tmp_path / "femorax_export_test.femorax.h5", "r") as f:
        assert "damping" not in f


def _pile(tmp_path, shape="circle"):
    """A pile of four beam elements in a 3 x 3 x 4 block of bricks, tied by an interface."""
    import femora.components.element.disp_beam_column  # noqa: F401

    model = Model(model_name="femorax_pile_test", model_path=str(tmp_path))
    soil = model.material.nd.elastic_isotropic(user_name="soil", E=2.0e5, nu=0.3, rho=2.0)
    brick = model.element.brick.std(ndof=3, material=soil)
    model.meshpart.volume.uniform_rectangular_grid(
        user_name="soil",
        element=brick,
        x_min=-1.5,
        x_max=1.5,
        y_min=-1.5,
        y_max=1.5,
        z_min=-4.0,
        z_max=0.0,
        nx=3,
        ny=3,
        nz=4,
    )
    section = model.section.beam.elastic(
        user_name="pile", E=3.0e7, A=0.28, Iz=6.4e-3, Iy=6.4e-3, G=1.2e7, J=1.3e-2
    )
    transformation = model.transformation.transformation3d(
        transf_type="Linear", vecxz_x=-1.0, vecxz_y=0.0, vecxz_z=0.0
    )
    beam = model.element.beam.disp(ndof=6, section=section, transformation=transformation, numIntgrPts=3)
    model.meshpart.line.single_line(
        user_name="pile", element=beam, x0=0.1, y0=0.2, z0=-3.0, x1=0.1, y1=0.2, z1=0.0, number_of_lines=4
    )
    options = {"width": 0.6, "height": 0.6, "_diagnostic_geometry": True} if shape == "rectangle" else {}
    model.interface.beam_solid_interface(
        name="pile_soil",
        beam_part="pile",
        solid_parts=["soil"],
        shape=shape,
        radius=0.3,
        n_long=4,
        **options,
    )
    model.assembler.create_section(meshparts=["soil"], num_partitions=0, merge_points=True)
    model.assembler.create_section(meshparts=["pile"], num_partitions=0, merge_points=False)
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    model.constraint.sp.fix_macro_z_min(dofs=[1, 1, 1], tol=1.0e-6)
    static = model.analysis.static(
        name="push",
        constraint_handler=model.analysis.constraint.penalty(alpha_s=1.0e12, alpha_m=1.0e12),
        numberer=model.analysis.numberer.rcm(),
        system=model.analysis.system.bandgeneral(),
        algorithm=model.analysis.algorithm.newton(),
        test=model.analysis.test.normdispincr(tol=1.0e-8, max_iter=10),
        integrator=model.analysis.integrator.loadcontrol(incr=1.0),
        num_steps=1,
    )
    model.process.add_step(static)
    return model


def test_export_writes_a_pile_interface(tmp_path):
    from femora.components.element.disp_beam_column import DispBeamColumnElement

    model = _pile(tmp_path)
    model.export()
    definitions = np.asarray(model.assembled_mesh.cell_data["ElementTag"])
    beams = [
        model.get_start_ele_tag() + cell
        for cell, definition in enumerate(definitions)
        if isinstance(model.element.get(int(definition)), DispBeamColumnElement)
    ]
    with h5py.File(tmp_path / "femorax_pile_test.femorax.h5", "r") as f:
        interface = f["interfaces/piles/000000"]
        assert interface.attrs["radius"] == 0.3 and interface.attrs["name"] == "pile_soil"
        assert (interface.attrs["n_peri"], interface.attrs["n_long"]) == (8, 4)
        assert "penalty_param" not in interface.attrs
        assert sorted(interface["elements"][()]) == beams
        bricks = set(interface["bricks"][()])
        tags = set(np.concatenate([f["elements"][name]["tags"][()] for name in f["elements"]]))
        assert bricks and bricks <= tags - set(beams)
        assert f["process/000000"].attrs["constraint_handler"] == "Transformation"


def test_a_pile_interface_that_is_not_round_is_refused(tmp_path):
    model = _pile(tmp_path, shape="rectangle")
    with pytest.raises(NotImplementedError, match="circular piles only"):
        model.export()
    assert not (tmp_path / "femorax_pile_test.femorax.h5").exists()


def _embedded_foundation(tmp_path, p=False):
    """A finer foundation block in a hole of a soil block, its x faces embedded in the soil."""
    model = Model(model_name="femorax_embedded_test", model_path=str(tmp_path))
    soil = model.material.nd.elastic_isotropic(user_name="soil", E=2.0e4, nu=0.3, rho=1.9)
    brick = model.element.brick.std(ndof=3, material=soil)
    blocks = {
        "south": (-3.0, 3.0, -3.0, -1.0, -4.0, 0.0),
        "north": (-3.0, 3.0, 1.0, 3.0, -4.0, 0.0),
        "west": (-3.0, -1.0, -1.0, 1.0, -4.0, 0.0),
        "east": (1.0, 3.0, -1.0, 1.0, -4.0, 0.0),
        "below": (-1.0, 1.0, -1.0, 1.0, -4.0, -2.0),
    }
    for name, (x0, x1, y0, y1, z0, z1) in blocks.items():
        model.meshpart.volume.uniform_rectangular_grid(
            user_name=name,
            element=brick,
            x_min=x0,
            x_max=x1,
            y_min=y0,
            y_max=y1,
            z_min=z0,
            z_max=z1,
            nx=int(x1 - x0),
            ny=int(y1 - y0),
            nz=int(z1 - z0),
        )
    model.meshpart.volume.uniform_rectangular_grid(
        user_name="foundation",
        element=brick,
        x_min=-1.0,
        x_max=1.0,
        y_min=-1.0,
        y_max=1.0,
        z_min=-2.0,
        z_max=0.0,
        nx=4,
        ny=4,
        nz=4,
    )
    model.assembler.create_section(list(blocks), num_partitions=0, merge_points=True)
    model.assembler.create_section(["foundation"], num_partitions=0, merge_points=True)
    model.interface.node_interface(
        name="walls",
        constrained_node="foundation",
        offset=0.1,
        normal_filter=[1, 0, 0],
        filter_tolerance=0.98,
        p=p,
        K=1.0e10,
    )
    model.assembler.assemble(merge_points=False, progress_callback=lambda *_: None)
    return model


def test_export_writes_embedded_nodes_as_constraints(tmp_path):
    from femora.components.element.asd_embedded_node import ASDEmbeddedNodeElement3D

    model = _embedded_foundation(tmp_path)
    model.export()
    mesh = model.assembled_mesh
    definitions = np.asarray(mesh.cell_data["ElementTag"])
    embedded = [
        cell
        for cell, definition in enumerate(definitions)
        if isinstance(model.element.get(int(definition)), ASDEmbeddedNodeElement3D)
    ]
    assert embedded
    first = mesh.get_cell(embedded[0]).point_ids
    with h5py.File(tmp_path / "femorax_embedded_test.femorax.h5", "r") as f:
        rows = f["constraints/mp/embedded_node"]
        assert len(rows["node"]) == len(embedded)
        assert set(rows["host"][()]) == {-1} and set(rows["rot"][()]) == {0}
        assert rows["corners"].shape == (len(embedded), 4)
        assert rows["node"][0] == first[0] + 1
        assert list(rows["corners"][0]) == [point + 1 for point in first[1:]]
        tags = np.concatenate([f["elements"][name]["tags"][()] for name in f["elements"]])
        assert len(tags) == mesh.n_cells - len(embedded)
        assert not set(tags) & {cell + 1 for cell in embedded}
        assert "interfaces" not in f
        assert "process" in f and len(f["process"]) == 0


def test_an_embedded_node_with_a_pressure_tie_is_refused(tmp_path):
    model = _embedded_foundation(tmp_path, p=True)
    with pytest.raises(ValueError, match="pressure DOFs"):
        model.export()
    assert not (tmp_path / "femorax_embedded_test.femorax.h5").exists()


def _elastic_cantilever(tmp_path, fiber=False):
    """A cantilever of two elasticBeamColumn elements."""
    import femora.components.element.elastic_beam_column  # noqa: F401
    import femora.components.section.fiber  # noqa: F401

    model = Model(model_name="femorax_elastic_beam_test", model_path=str(tmp_path))
    if fiber:
        steel = model.material.uniaxial.elastic(user_name="steel", E=2.0e8)
        section = model.section.fiber.section(user_name="fibers", GJ=1.0e4)
        section.add_fiber(y_loc=0.1, z_loc=0.1, area=1.0e-3, material=steel)
    else:
        section = model.section.beam.elastic(
            user_name="column", E=2.0e8, A=0.04, Iz=1.3e-4, Iy=1.3e-4, G=7.7e7, J=2.2e-4
        )
    transformation = model.transformation.transformation3d(
        transf_type="Linear", vecxz_x=0.0, vecxz_y=0.0, vecxz_z=1.0
    )
    beam = model.element.beam.elastic(
        ndof=6, section=section, transformation=transformation, massDens=7.85e-2, cMass=True
    )
    model.meshpart.line.single_line(
        user_name="cantilever", element=beam, x0=0.0, y0=0.0, z0=0.0, x1=4.0, y1=0.0, z1=0.0, number_of_lines=2
    )
    model.assembler.create_section(meshparts=["cantilever"], num_partitions=0, merge_points=True)
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    return model, section, transformation


def test_elastic_beam_columns_are_written_as_displacement_beams(tmp_path):
    model, section, transformation = _elastic_cantilever(tmp_path)
    model.export()
    with h5py.File(tmp_path / "femorax_elastic_beam_test.femorax.h5", "r") as f:
        group = f["elements/000000"]
        assert group.attrs["type"] == "dispBeamColumn"
        assert group.attrs["section"] == section.tag
        assert group.attrs["transformation"] == transformation.tag
        assert group.attrs["integration_points"] == 2
        assert group.attrs["mass_per_length"] == 7.85e-2
        assert group.attrs["consistent_mass"] == 1
        assert group["connectivity"].shape == (2, 2)
        assert f[f"sections/{section.tag}"].attrs["type"] == "Elastic"


def test_an_elastic_beam_column_with_a_nonlinear_section_is_refused(tmp_path):
    model, _, _ = _elastic_cantilever(tmp_path, fiber=True)
    with pytest.raises(ValueError, match="ElasticSection"):
        model.export()


def test_a_vtkhdf_recorder_of_nodes_is_written_as_stations(tmp_path):
    model = _column(tmp_path)
    stations = model.recorder.vtkhdf(
        file_base_name="stations.vtkhdf", resp_types=["disp", "accel"], delta_t=0.01, nodes=[9, 1, 5]
    )
    model.process.add_step(stations, "Record the stations")
    target = tmp_path / "model.femorax.h5"
    model.export(str(target))
    with h5py.File(target, "r") as f:
        group = next(g for g in f["recorders"].values() if g.attrs["file"].startswith("stations"))
        assert group.attrs["type"] == "VTKHDF"
        assert group.attrs["responses"] == "disp accel"
        assert group["nodes"].dtype == np.int32
        assert group["nodes"][()].tolist() == [9, 1, 5]
        assert "elements" not in group
    with pytest.raises(NotImplementedError, match="model.export"):
        stations.to_tcl()


@pytest.mark.parametrize(
    "options, message",
    [
        ({"nodes": []}, "at least one node"),
        ({"nodes": [1, 2, 1]}, "repeat"),
        ({"nodes": [1], "resp_types": ["disp", "stress3D6"]}, "nodal fields only"),
        ({"nodes": [1], "region": 1}, "without region or group"),
    ],
)
def test_a_vtkhdf_recorder_of_nodes_is_checked(tmp_path, options, message):
    model = _column(tmp_path)
    arguments = {"file_base_name": "stations.vtkhdf", "resp_types": ["disp"]}
    arguments.update(options)
    with pytest.raises(ValueError, match=message):
        model.recorder.vtkhdf(**arguments)


def test_export_writes_a_pml_layer(tmp_path):
    model = Model(model_name="femorax_pml_test", model_path=str(tmp_path))
    soil = model.material.nd.elastic_isotropic(user_name="soil", E=2.0e8, nu=0.25, rho=2000.0)
    brick = model.element.brick.std(ndof=3, material=soil)
    model.meshpart.volume.uniform_rectangular_grid(
        user_name="soil",
        element=brick,
        x_min=-1.0,
        x_max=1.0,
        y_min=-1.0,
        y_max=1.0,
        z_min=-2.0,
        z_max=0.0,
        nx=2,
        ny=2,
        nz=2,
    )
    model.interface.boundary.absorber(
        num_layers=1,
        num_partitions=1,
        partition_algo="kd-tree",
        geometry="Rectangular",
        rayleigh_damping=0.10,
        match_damping=False,
        boundary_type="PML",
    )
    model.assembler.create_section(meshparts=["soil"], num_partitions=0, merge_points=True)
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    model.constraint.sp.fix_macro_z_min(dofs=[1] * 9, tol=1.0e-6)
    model.export()
    with h5py.File(tmp_path / "femorax_pml_test.femorax.h5", "r") as f:
        assert tuple(f.attrs["schema_version"]) == SCHEMA_VERSION
        groups = [f[f"elements/{name}"] for name in f["elements"]]
        pmls = [group for group in groups if group.attrs["type"] == "PML"]
        # One group per face, edge and corner region of the layer: four sides, the base,
        # eight edges and four corners, each with its own reference point and normal.
        assert len(pmls) == 17
        ndf = dict(zip(f["nodes/tags"][:], f["nodes/ndf"][:]))
        normals = set()
        for pml in pmls:
            assert pml.attrs["material"] == soil.tag
            assert pml.attrs["thickness"] == 1.0
            assert pml.attrs["mesh_type"] == "General"
            np.testing.assert_allclose(pml.attrs["newmark"], [0.5, 0.25, 1.0 / 12.0, 1.0 / 48.0])
            assert pml.attrs["m"] == 2.0 and pml.attrs["R"] == 1.0e-8
            assert "Cp" not in pml.attrs and "alpha0" not in pml.attrs and "beta0" not in pml.attrs
            assert pml["connectivity"].shape[1] == 8
            assert {int(ndf[n]) for n in pml["connectivity"][:].ravel()} == {9}
            normals.add(tuple(pml.attrs["mesh_parameters"][3:]))
        assert len(normals) == 17
        (side,) = [pml for pml in pmls if tuple(pml.attrs["mesh_parameters"][3:]) == (1.0, 0.0, 0.0)]
        np.testing.assert_allclose(side.attrs["mesh_parameters"], [1.0, 0.0, 0.0, 1.0, 0.0, 0.0])
        assert "equal_dof" in f["constraints/mp"]


def test_a_pml_element_with_alpha_and_beta_writes_them(tmp_path):
    model = Model(model_name="femorax_pml_element_test", model_path=str(tmp_path))
    soil = model.material.nd.elastic_isotropic(user_name="soil", E=2.0e8, nu=0.25, rho=2000.0)
    element = model.element.brick.pml3d(
        ndof=9,
        material=soil,
        PML_Thickness=2.0,
        meshType="general",
        meshTypeParameters=[1.0, 0.0, -2.0, 1.0, 0.0, 0.0],
        alpha0=3.0,
        beta0=150.0,
    )
    with ModelFile(str(tmp_path / "pml.h5")) as out:
        element.export(out.group("elements/000000"))
    with h5py.File(tmp_path / "pml.h5", "r") as f:
        attrs = f["elements/000000"].attrs
        assert attrs["type"] == "PML" and attrs["mesh_type"] == "General"
        assert attrs["alpha0"] == 3.0 and attrs["beta0"] == 150.0
        assert "m" not in attrs and "R" not in attrs and "Cp" not in attrs


def _contact_foundation(tmp_path):
    """A foundation block 0.5 m into a soil block, its base in frictional contact with the soil."""
    model = Model(model_name="femorax_contact_test", model_path=str(tmp_path))
    soil = model.material.nd.elastic_isotropic(user_name="soil", E=2.0e4, nu=0.3, rho=1.9)
    model.meshpart.volume.uniform_rectangular_grid(
        user_name="soil",
        element=model.element.brick.std(ndof=3, material=soil),
        x_min=-2.0,
        x_max=2.0,
        y_min=-2.0,
        y_max=2.0,
        z_min=-2.0,
        z_max=0.0,
        nx=2,
        ny=2,
        nz=2,
    )
    concrete = model.material.nd.elastic_isotropic(user_name="concrete", E=3.0e7, nu=0.2, rho=2.5)
    model.meshpart.volume.uniform_rectangular_grid(
        user_name="block",
        element=model.element.brick.std(ndof=3, material=concrete),
        x_min=-0.5,
        x_max=0.5,
        y_min=-0.5,
        y_max=0.5,
        z_min=-0.5,
        z_max=0.5,
        nx=2,
        ny=2,
        nz=2,
    )
    model.assembler.create_section(["soil", "block"], num_partitions=0, merge_points=False)
    model.interface.node_interface(
        name="base",
        constrained_node="block",
        retained_nodes=["soil"],
        normal_filter=[0.0, 0.0, -1.0],
        contact=True,
        Kn=1.0e6,
        Kt=2.0e6,
        mu=0.4,
        int_type=1,
    )
    model.assembler.assemble(merge_points=False, progress_callback=lambda *_: None)
    return model


def test_export_writes_embedded_node_contact_elements(tmp_path):
    from femora.components.element.embedded_node_contact import EmbeddedNodeContact3D

    model = _contact_foundation(tmp_path)
    model.export()
    mesh = model.assembled_mesh
    definitions = np.asarray(mesh.cell_data["ElementTag"])
    contacts = [
        cell
        for cell, definition in enumerate(definitions)
        if isinstance(model.element.get(int(definition)), EmbeddedNodeContact3D)
    ]
    assert contacts
    with h5py.File(tmp_path / "femorax_contact_test.femorax.h5", "r") as f:
        (group,) = [g for g in f["elements"].values() if g.attrs["type"] == "EmbeddedNodeContact"]
        assert group.attrs["Kn"] == 1.0e6 and group.attrs["Kt"] == 2.0e6
        assert group.attrs["mu"] == 0.4 and group.attrs["int_type"] == 1
        assert "material" not in group.attrs
        assert list(group["tags"][()]) == [cell + 1 for cell in contacts]
        assert group["connectivity"].shape == (len(contacts), 5)
        assert list(group["connectivity"][0]) == [point + 1 for point in mesh.get_cell(contacts[0]).point_ids]
        np.testing.assert_allclose(group["orient"][()], np.tile([0.0, 0.0, 1.0], (len(contacts), 1)), atol=1e-12)
        assert "embedded_node" not in f.get("constraints/mp", {})


def test_embedded_node_contact_with_scaled_stiffness_is_refused(tmp_path):
    element = Model().element.special.embedded_node_contact(
        ndof=3, Kn=1.0, Kt=1.0, mu=0.5, scale_map={1: 2.0}
    )
    with ModelFile(str(tmp_path / "contact.h5")) as out:
        with pytest.raises(ValueError, match="scale_map"):
            element.export(out.group("elements/000000"))
