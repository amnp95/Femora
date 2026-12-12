# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Mass and connectivity of section trusses in native line meshes."""

import h5py
import numpy as np
import pytest

from femora import Model


def bar_model(ndof=3, rho=0.0):
    model = Model()
    steel = model.material.uniaxial.steel02(Fy=350, E0=200000, b=0.02)
    section = model.section.fiber.section(user_name="bar", GJ=100)
    section.add_fiber(y_loc=0, z_loc=0, area=2, material=steel)
    return model, model.element.beam.truss(ndof=ndof, section=section, rho=rho)


@pytest.mark.parametrize("ndof", [2, 3, 6])
@pytest.mark.parametrize("merge", [False, True])
@pytest.mark.parametrize("structured", [False, True])
def test_density_lumps_only_translational_mass(ndof, merge, structured):
    model, bar = bar_model(ndof)
    args = dict(user_name="bars", element=bar, merge_points=merge, number_of_lines=2, density=3)
    if structured:
        part = model.meshpart.line.structured_lines(grid_size_1=1, grid_size_2=0, length=4, **args)
        count = 2
    else:
        part = model.meshpart.line.single_line(x1=4, **args)
        count = 1

    mesh = part.mesh
    assert mesh.n_cells == 2 * count
    assert mesh.n_points == (3 if merge else 4) * count
    mass = mesh.point_data["Mass"]
    # Each two-unit segment contributes 3 * 2 * 2 / 2 to each endpoint.
    expected = 6 * np.bincount(mesh.cell_connectivity)
    for dof in range(min(ndof, 3)):
        np.testing.assert_array_equal(mass[:, dof], expected)
    np.testing.assert_array_equal(mass[:, min(ndof, 3):], 0)


@pytest.mark.parametrize("factory", ["single_line", "structured_lines"])
def test_element_rho_excludes_mesh_mass(factory):
    model, bar = bar_model(rho=4)
    make = getattr(model.meshpart.line, factory)
    with pytest.raises(ValueError, match="counted twice"):
        make(user_name="double", element=bar, density=3)
    with pytest.warns(FutureWarning), pytest.raises(ValueError, match="counted twice"):
        make(user_name="alias", element=bar, mass_per_length=6)
    part = make(user_name="element_only", element=bar)
    np.testing.assert_array_equal(part.mesh.point_data["Mass"], 0)


def test_assembled_mass_and_connectivity(tmp_path):
    model, bar = bar_model(ndof=6)
    model.meshpart.line.single_line(user_name="line", element=bar, x1=4, number_of_lines=2, density=3)
    model.assembler.create_section(["line"], num_partitions=0)
    model.assembler.assemble(merge_points=True, progress_callback=lambda *_: None)
    path = tmp_path / "bar.femorax.h5"
    model.export(str(path))
    with h5py.File(path) as data:
        group = data["elements/000000"]
        assert group.attrs["type"] == "trussSection"
        assert "rho" not in group.attrs
        assert group["connectivity"].shape == (2, 2)
        dofs = data["mass/dof"][:]
        assert set(dofs) == {1, 2, 3}
        for dof in (1, 2, 3):
            np.testing.assert_array_equal(sorted(data["mass/value"][:][dofs == dof]), [6, 6, 12])
