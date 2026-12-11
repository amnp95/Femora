# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Tests for Concrete02Material using the manager-owned architecture."""

import h5py
import pytest

from femora.components.material.uniaxial import Concrete02Material
from femora.core.model import Model
from femora.io.model_file import ModelFile


@pytest.fixture(autouse=True)
def manager():
    mm = Model()
    mm.clear_model()
    yield mm.material
    mm.clear_model()


def test_concrete02_tcl_output_without_tension_branch(manager):
    mat = manager.add(Concrete02Material(user_name="C1", fc=-30.0, epsc0=-0.002, fcu=-6.0, epscu=-0.02))
    assert mat.to_tcl() == f"uniaxialMaterial Concrete02 {mat.tag} -30.0 -0.002 -6.0 -0.02; # C1"


def test_concrete02_tcl_output_with_tension_branch(manager):
    mat = manager.add(
        Concrete02Material(user_name="C2", fc=-30.0, epsc0=-0.002, fcu=-6.0, epscu=-0.02, rat=0.1, ft=3.0, Ets=1500.0)
    )
    assert mat.to_tcl() == f"uniaxialMaterial Concrete02 {mat.tag} -30.0 -0.002 -6.0 -0.02 0.1 3.0 1500.0; # C2"


def test_concrete02_factory_registers_the_material():
    model = Model()
    core = model.material.uniaxial.concrete02(user_name="core", fc=-34.5e3, epsc0=-0.002, fcu=-6.9e3, epscu=-0.02)
    assert isinstance(core, Concrete02Material)
    assert core.tag is not None


@pytest.mark.parametrize(
    "kwargs, message",
    [
        (dict(epsc0=-0.002, fcu=-6.0, epscu=-0.02), "requires 'fc'"),
        (dict(fc=0.0, epsc0=-0.002, fcu=-6.0, epscu=-0.02), "'fc' must be nonzero"),
        (dict(fc=-30.0, epsc0="x", fcu=-6.0, epscu=-0.02), "Must be numeric"),
        (dict(fc=-30.0, epsc0=-0.002, fcu=-6.0, epscu=-0.02, rat=0.1), "provide all of rat, ft, Ets"),
        (dict(fc=-30.0, epsc0=-0.002, fcu=-6.0, epscu=-0.02, rat=0.1, ft=-3.0, Ets=1.0), "'ft' must be non-negative"),
    ],
)
def test_concrete02_validation(kwargs, message):
    with pytest.raises(ValueError, match=message):
        Concrete02Material(user_name="bad", **kwargs)


def test_concrete02_export_writes_the_schema_attributes(manager, tmp_path):
    short = manager.add(Concrete02Material(user_name="C3", fc=-30.0, epsc0=-0.002, fcu=-6.0, epscu=-0.02))
    full = manager.add(
        Concrete02Material(user_name="C4", fc=-30.0, epsc0=-0.002, fcu=-6.0, epscu=-0.02, rat=0.1, ft=3.0, Ets=1500.0)
    )
    path = tmp_path / "materials.h5"
    with ModelFile(str(path)) as out:
        short.export(out.group("short"))
        full.export(out.group("full"))
    with h5py.File(path, "r") as f:
        assert dict(f["short"].attrs) == {"type": "Concrete02", "fc": -30.0, "epsc0": -0.002, "fcu": -6.0, "epscu": -0.02}
        assert f["full"].attrs["rat"] == 0.1 and f["full"].attrs["ft"] == 3.0 and f["full"].attrs["Ets"] == 1500.0
