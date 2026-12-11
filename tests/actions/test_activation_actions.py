# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

import femora.components.element.std_brick  # noqa: F401
import femora.components.material.nd  # noqa: F401
import h5py
import pytest

from femora.components.actions.activation import ActivateAction, DeactivateAction
from femora.core.model import Model


def _two_lifts(tmp_path, start_ele=1):
    """A column of two lifts, 'lower' (2 bricks) and 'upper' (1 brick), assembled."""
    model = Model(model_name="lifts", model_path=str(tmp_path))
    model.set_eletag_start(start_ele)
    soil = model.material.nd.elastic_isotropic(user_name="soil", E=1.0e5, nu=0.3, rho=2.0)
    brick = model.element.brick.std(ndof=3, material=soil, b3=-19.62, lumped=True)
    for name, z0, z1, nz in (("lower", -2.0, 0.0, 2), ("upper", 0.0, 1.0, 1)):
        model.meshpart.volume.uniform_rectangular_grid(
            user_name=name, element=brick, region=None,
            x_min=0.0, x_max=1.0, y_min=0.0, y_max=1.0, z_min=z0, z_max=z1, nx=1, ny=1, nz=nz,
        )
    model.assembler.create_section(meshparts=["lower", "upper"], num_partitions=0, merge_points=True)
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    model.constraint.sp.fix_macro_z_min(dofs=[1, 1, 1], tol=1.0e-6)
    return model


def _part_tags(model, name):
    mesh = model.assembled_mesh
    part = model.meshpart.get(name)
    cells = [i for i, t in enumerate(mesh.cell_data["MeshPartTag_celldata"]) if int(t) == int(part.tag)]
    return [model.get_start_ele_tag() + i for i in cells]


def test_factories_return_the_actions():
    model = Model()
    assert isinstance(model.actions.activate(elements=[1]), ActivateAction)
    assert isinstance(model.actions.deactivate(elements=[1]), DeactivateAction)


def test_arguments_are_checked():
    model = Model()
    with pytest.raises(ValueError, match="needs mesh parts or element tags"):
        model.actions.activate()
    with pytest.raises(ValueError, match="not registered"):
        model.actions.activate(meshparts="missing")
    with pytest.raises(TypeError, match="integers"):
        model.actions.deactivate(elements=[1.5])


def test_opensees_has_no_form_yet():
    model = Model()
    with pytest.raises(NotImplementedError, match="model.export"):
        model.actions.activate(elements=[1]).to_tcl()
    with pytest.raises(NotImplementedError, match="model.export"):
        model.actions.deactivate(elements=[1]).to_tcl()


def test_mesh_parts_resolve_to_their_element_tags(tmp_path):
    model = _two_lifts(tmp_path, start_ele=101)
    upper = _part_tags(model, "upper")
    lower = _part_tags(model, "lower")
    assert len(upper) == 1 and len(lower) == 2
    assert model.actions.activate(meshparts="upper").element_tags() == upper
    part = model.meshpart.get("upper")
    assert model.actions.activate(meshparts=[part]).element_tags() == upper
    assert model.actions.activate(meshparts=part.tag).element_tags() == upper
    both = model.actions.deactivate(meshparts=["upper"], elements=[lower[0], upper[0]]).element_tags()
    assert both == sorted(upper + [lower[0]])


def test_unknown_element_tags_are_refused(tmp_path):
    model = _two_lifts(tmp_path, start_ele=101)
    with pytest.raises(ValueError, match="Element 1 is not an element"):
        model.actions.activate(elements=[1]).element_tags()
    with pytest.raises(ValueError, match="assembled mesh"):
        Model().actions.activate(elements=[1]).element_tags()


def test_export_writes_activate_and_deactivate_steps(tmp_path):
    model = _two_lifts(tmp_path)
    model.process.add_step(model.analysis.gravity(), "The lower lift at rest")
    model.process.add_step(model.actions.activate(meshparts="upper"), "Place the upper lift")
    model.process.add_step(model.analysis.gravity(), "At rest again")
    model.process.add_step(model.actions.deactivate(meshparts="upper"), "Excavate it")
    path = tmp_path / "lifts.femorax.h5"
    model.export(str(path))
    with h5py.File(path, "r") as f:
        steps = [f["process"][key] for key in sorted(f["process"])]
        assert steps[1].attrs["kind"] == "activate"
        assert list(steps[1]["elements"][()]) == _part_tags(model, "upper")
        assert steps[3].attrs["kind"] == "deactivate"
        assert list(steps[3]["elements"][()]) == _part_tags(model, "upper")
