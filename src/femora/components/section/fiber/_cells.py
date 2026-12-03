# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Fibers of patches and layers, cut as OpenSees cuts them.

The FemoraX model file stores a fiber section as its list of fibers. These
functions reproduce OpenSees' ``QuadPatch``, ``CircPatch``,
``StraightReinfLayer`` and ``CircReinfLayer`` with the same operations in the
same order, so both solvers integrate the same fibers to the last digit. They
differ from the approximate discretization Femora uses for section
properties.
"""

from __future__ import annotations

import math
from typing import List, Sequence, Tuple

Fiber = Tuple[float, float, float]


def quad_patch_fibers(
    num_subdiv_ij: int, num_subdiv_jk: int, vertices: Sequence[Tuple[float, float]]
) -> List[Fiber]:
    """Return the fibers of a quadrilateral patch.

    The patch is mapped bilinearly from its four vertices; each cell's area and
    centroid are those of the quadrilateral through its mapped corners.

    Args:
        num_subdiv_ij: Number of cells along the edge from vertex I to J.
        num_subdiv_jk: Number of cells along the edge from vertex J to K.
        vertices: The four vertices ``(y, z)`` in the order I, J, K, L.

    Returns:
        list[tuple[float, float, float]]: ``(y, z, area)`` of each cell, the
        cells along I-J varying fastest.
    """
    fibers = []
    d_xi = 2.0 / num_subdiv_ij
    d_eta = 2.0 / num_subdiv_jk
    for j in range(num_subdiv_jk):
        for i in range(num_subdiv_ij):
            natural = [
                (-1.0 + d_xi * i, -1.0 + d_eta * j),
                (-1.0 + d_xi * (i + 1), -1.0 + d_eta * j),
                (-1.0 + d_xi * (i + 1), -1.0 + d_eta * (j + 1)),
                (-1.0 + d_xi * i, -1.0 + d_eta * (j + 1)),
            ]
            corners = []
            for xi, eta in natural:
                shape = [
                    (1.0 - xi) * (1.0 - eta) / 4.0,
                    (1.0 + xi) * (1.0 - eta) / 4.0,
                    (1.0 + xi) * (1.0 + eta) / 4.0,
                    (1.0 - xi) * (1.0 + eta) / 4.0,
                ]
                y = z = 0.0
                for k in range(4):
                    y += shape[k] * vertices[k][0]
                    z += shape[k] * vertices[k][1]
                corners.append((y, z))
            area = 0.0
            for k in range(4):
                k1 = (k + 1) % 4
                area += (corners[k1][1] - corners[k][1]) * (corners[k1][0] + corners[k][0])
            area /= 2.0
            cgy = cgz = 0.0
            for k in range(4):
                k1 = (k + 1) % 4
                yi, zi = corners[k]
                dyi = corners[k1][0] - yi
                dzi = corners[k1][1] - zi
                integral = yi * zi + (yi * dzi + zi * dyi) / 2.0 + dyi * dzi / 3.0
                cgy -= dyi * integral
                cgz += dzi * integral
            fibers.append((cgy / area, cgz / area, area))
    return fibers


def circ_patch_fibers(
    num_subdiv_circ: int,
    num_subdiv_rad: int,
    y_center: float,
    z_center: float,
    int_rad: float,
    ext_rad: float,
    start_ang: float,
    end_ang: float,
) -> List[Fiber]:
    """Return the fibers of a circular patch.

    Each cell is an annular sector; its area and centroid are exact.

    Args:
        num_subdiv_circ: Number of cells around the arc.
        num_subdiv_rad: Number of cells along the radius.
        y_center: Y-coordinate of the center.
        z_center: Z-coordinate of the center.
        int_rad: Inner radius.
        ext_rad: Outer radius.
        start_ang: Starting angle in degrees.
        end_ang: Ending angle in degrees.

    Returns:
        list[tuple[float, float, float]]: ``(y, z, area)`` of each cell, the
        cells around the arc varying fastest.
    """
    fibers = []
    pi = math.acos(-1.0)
    theta_start = pi * start_ang / 180.0
    theta_end = pi * end_ang / 180.0
    d_rad = (ext_rad - int_rad) / num_subdiv_rad
    d_theta = (theta_end - theta_start) / num_subdiv_circ
    for j in range(num_subdiv_rad):
        r1 = int_rad + d_rad * j
        r2 = r1 + d_rad
        for i in range(num_subdiv_circ):
            theta = (theta_start + d_theta * i) + d_theta / 2.0
            half = d_theta / 2.0
            outer_area = half * r2 * r2
            outer_centroid = 2.0 * r2 * math.sin(half) / (3.0 * half)
            inner_area = half * r1 * r1
            inner_centroid = 2.0 * r1 * math.sin(half) / (3.0 * half)
            area = outer_area - inner_area
            centroid = (outer_area * outer_centroid - inner_area * inner_centroid) / area
            fibers.append(
                (math.cos(theta) * centroid + y_center, math.sin(theta) * centroid + z_center, area)
            )
    return fibers


def straight_layer_fibers(
    num_fibers: int, area: float, y1: float, z1: float, y2: float, z2: float
) -> List[Fiber]:
    """Return the fibers of a straight layer.

    The fibers are spaced evenly from the start point to the end point, both
    included; a single fiber sits at the midpoint.

    Args:
        num_fibers: Number of fibers.
        area: Area of each fiber.
        y1: Y-coordinate of the start point.
        z1: Z-coordinate of the start point.
        y2: Y-coordinate of the end point.
        z2: Z-coordinate of the end point.

    Returns:
        list[tuple[float, float, float]]: ``(y, z, area)`` of each fiber, from
        the start point.
    """
    if num_fibers == 1:
        return [((y1 + y2) / 2, (z1 + z2) / 2, area)]
    dy = (y2 - y1) / (num_fibers - 1)
    dz = (z2 - z1) / (num_fibers - 1)
    return [(y1 + dy * i, z1 + dz * i, area) for i in range(num_fibers)]


def circ_layer_fibers(
    num_fibers: int,
    area: float,
    y_center: float,
    z_center: float,
    radius: float,
    start_ang: float,
    end_ang: float,
) -> List[Fiber]:
    """Return the fibers of a circular layer.

    The fibers are spaced evenly from the starting to the ending angle, both
    included. An arc of 360 degrees or more is a full circle: its last fiber
    is one spacing short of the first.

    Args:
        num_fibers: Number of fibers.
        area: Area of each fiber.
        y_center: Y-coordinate of the center.
        z_center: Z-coordinate of the center.
        radius: Radius of the arc.
        start_ang: Starting angle in degrees.
        end_ang: Ending angle in degrees.

    Returns:
        list[tuple[float, float, float]]: ``(y, z, area)`` of each fiber, from
        the starting angle.
    """
    if end_ang - start_ang >= 360.0 and num_fibers > 0:
        end_ang = start_ang + 360.0 - 360.0 / num_fibers
    pi = math.acos(-1.0)
    theta_start = pi * start_ang / 180.0
    theta_end = pi * end_ang / 180.0
    d_theta = (theta_end - theta_start) / (num_fibers - 1) if num_fibers > 1 else 0.0
    return [
        (
            y_center + radius * math.cos(theta_start + d_theta * i),
            z_center + radius * math.sin(theta_start + d_theta * i),
            area,
        )
        for i in range(num_fibers)
    ]
