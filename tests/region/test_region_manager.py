# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

import inspect

import pytest

from femora.core.model import Model
from femora.components.region.regions import GlobalRegion
from femora.core.region_manager import RegionManager


@pytest.fixture
def mesh_maker():
    mk = Model()
    mk.clear_model()
    return mk


def test_region_manager_has_no_global_region_method():
    assert not inspect.isfunction(getattr(RegionManager, "GlobalRegion", None))


def test_global_region_property(mesh_maker):
    rm = mesh_maker.region
    global_region = rm.global_region
    assert isinstance(global_region, GlobalRegion)
    assert global_region.tag == 0
    assert rm.get(0) is global_region


def test_global_region_survives_clear(mesh_maker):
    rm = mesh_maker.region
    before = rm.global_region
    rm.node(user_name="nr1")
    rm.clear()
    after = rm.global_region
    assert after.tag == 0
    assert rm.get(0) is after
    assert after is not before


def test_duplicate_region_manager_rejected(mesh_maker):
    with pytest.raises(ValueError, match="already owns a region manager"):
        RegionManager(mesh_maker)


def test_element_region_additional_nodes(mesh_maker):
    region = mesh_maker.region.element()
    region.add_nodes([12, 10, 12])
    region.add_nodes([11])
    assert region.additional_nodes == (10, 11, 12)
    with pytest.raises(ValueError, match="unknown node 12"):
        region.rayleigh_nodes(start_tag=10, count=2)
    with pytest.raises(ValueError, match="integers"):
        region.add_nodes([13, 14.5])
    assert region.additional_nodes == (10, 11, 12)
    with pytest.raises(ValueError, match="element-only"):
        mesh_maker.region.element(element_only=True).add_nodes([10])
