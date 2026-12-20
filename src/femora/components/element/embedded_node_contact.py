# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

from __future__ import annotations

import math
from typing import TYPE_CHECKING, List

from femora.core.element_base import Element

if TYPE_CHECKING:
    from femora.io.model_file import ModelFileGroup


class EmbeddedNodeContact3D(Element):
    """Frictional contact between a node and a host tetrahedron.

    The constrained node is followed by the four nodes of the tetrahedron that
    contains it. The contact normal can be supplied per constrained node, which
    allows an interface builder to orient contact around a curved surface.
    """

    def __init__(
        self,
        ndof: int,
        Kn: float,
        Kt: float,
        mu: float,
        orient: list[float] | tuple[float, float, float] | None = None,
        orient_map: dict[int, list[float]] | None = None,
        int_type: int = 0,
        scale_map: dict[int, float] | None = None,
        **kwargs,
    ) -> None:
        """Create an EmbeddedNodeContact3D definition with validated contact inputs.

        Args:
            ndof: Number of DOFs per node. Must be 3, 4, or 6.
            Kn: Normal penalty stiffness (force per length). Must be positive.
            Kt: Tangential penalty stiffness (force per length). Must be
                positive.
            mu: Mohr-Coulomb friction coefficient. Must be non-negative.
            orient: Contact normal ``[nx, ny, nz]`` for every element, pointing
                from the host tetrahedron toward the constrained node.
            orient_map: Contact normal per constrained node tag; overrides
                ``orient`` for that node.
            int_type: Contact integration type: 0 for implicit or 1 for
                IMPL-EX.
            scale_map: Factor per constrained node tag that multiplies ``Kn``
                and ``Kt`` for that node, such as its tributary area when the
                stiffnesses are given per unit area.
            **kwargs: Additional element parameters stored on the base element.

        Raises:
            ValueError: If ``ndof`` is unsupported, if a stiffness, the
                friction coefficient or ``int_type`` is invalid, if a normal is
                not a finite nonzero 3-vector, or if a scale factor is not a
                positive finite number.
        """
        if ndof not in (3, 4, 6):
            raise ValueError("EmbeddedNodeContact3D requires 3, 4, or 6 DOFs")
        if not math.isfinite(Kn) or Kn <= 0.0:
            raise ValueError("Kn must be a positive finite number")
        if not math.isfinite(Kt) or Kt <= 0.0:
            raise ValueError("Kt must be a positive finite number")
        if not math.isfinite(mu) or mu < 0.0:
            raise ValueError("mu must be a non-negative finite number")
        if int_type not in (0, 1):
            raise ValueError("int_type must be 0 (implicit) or 1 (IMPL-EX)")

        self.Kn = float(Kn)
        self.Kt = float(Kt)
        self.mu = float(mu)
        self.orient = self._validate_orientation(orient) if orient is not None else None
        self.orient_map = {
            int(node): self._validate_orientation(direction)
            for node, direction in (orient_map or {}).items()
        }
        self.int_type = int(int_type)
        self.scale_map = {}
        for node, factor in (scale_map or {}).items():
            factor = float(factor)
            if not math.isfinite(factor) or factor <= 0.0:
                raise ValueError("scale_map factors must be positive finite numbers")
            self.scale_map[int(node)] = factor
        super().__init__("EmbeddedNodeContact", ndof, material=None, **kwargs)

    @staticmethod
    def _validate_orientation(direction) -> tuple[float, float, float]:
        if not isinstance(direction, (list, tuple)) or len(direction) != 3:
            raise ValueError("orient must contain three components")
        values = tuple(float(value) for value in direction)
        if not all(math.isfinite(value) for value in values):
            raise ValueError("orient components must be finite")
        if math.sqrt(sum(value * value for value in values)) <= 1.0e-12:
            raise ValueError("orient cannot be the zero vector")
        return values

    def to_tcl(self, tag: int, nodes: List[int]) -> str:
        if len(nodes) != 5:
            raise ValueError(
                "EmbeddedNodeContact3D requires 5 nodes "
                "(1 constrained node and 4 retained nodes)"
            )

        scale = self.scale_map.get(nodes[0], 1.0)
        command = (
            f"element EmbeddedNodeContact {tag} "
            f"{' '.join(str(node) for node in nodes)} "
            f"{self.Kn * scale} {self.Kt * scale} {self.mu}"
        )
        direction = self.orient_map.get(nodes[0], self.orient)
        if direction is not None:
            command += f" -orient {direction[0]} {direction[1]} {direction[2]}"
        command += f" -intType {self.int_type}"
        return command

    def orientation(self, node: int) -> tuple[float, float, float]:
        """Return the contact normal of the element of one constrained node.

        Args:
            node: Tag of the constrained node.

        Returns:
            tuple[float, float, float]: The node's normal from ``orient_map``,
            otherwise ``orient``, otherwise global x, the element's default.
        """
        direction = self.orient_map.get(int(node), self.orient)
        return direction if direction is not None else (1.0, 0.0, 0.0)

    def export(self, out: "ModelFileGroup") -> None:
        """Write this element definition into its group of a FemoraX model file.

        The exporter adds each element's contact normal (``orientation``) as
        the group's ``orient`` dataset.

        Args:
            out: Group ``/elements/<index>`` of the model file.

        Raises:
            ValueError: If ``scale_map`` is set: the model file holds one
                ``Kn`` and ``Kt`` per definition.
        """
        if self.scale_map:
            raise ValueError(
                "EmbeddedNodeContact3D with scale_map (area-scaled stiffness) cannot be "
                "written to a FemoraX model file yet; use model.export_to_tcl()"
            )
        out.attributes(
            type="EmbeddedNodeContact",
            Kn=self.Kn,
            Kt=self.Kt,
            mu=self.mu,
            int_type=self.int_type,
        )
