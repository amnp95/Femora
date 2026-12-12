# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Steel02 cyclic steel for uniaxial fibers."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from femora.core.material_base import Material

if TYPE_CHECKING:
    from femora.io.model_file import ModelFileGroup


class Steel02Material(Material):
    """Steel with a smooth transition between elastic and plastic response."""

    def __init__(
        self, user_name: str = "Unnamed", *, Fy: float, E0: float, b: float,
        R0: float = 15.0, cR1: float = 0.925, cR2: float = 0.15,
        a1: float = 0.0, a2: float = 1.0, a3: float = 0.0, a4: float = 1.0,
    ) -> None:
        """Define a Steel02 material with zero initial stress.

        Args:
            user_name: Material label.
            Fy: Positive yield stress.
            E0: Positive initial elastic modulus.
            b: Ratio of post-yield to initial stiffness.
            R0: Initial transition curvature.
            cR1: Reduction in curvature after yielding.
            cR2: Plastic strain scale for the curvature change.
            a1: Compression envelope expansion.
            a2: Compression strain scale.
            a3: Tension envelope expansion.
            a4: Tension strain scale.
        """
        super().__init__("uniaxialMaterial", "Steel02", user_name)
        values = dict(Fy=Fy, E0=E0, b=b, R0=R0, cR1=cR1, cR2=cR2, a1=a1, a2=a2, a3=a3, a4=a4)
        self.params = {key: float(value) for key, value in values.items()}
        for key, value in self.params.items():
            if not math.isfinite(value):
                raise ValueError(f"{key} must be finite")
            if key in ("Fy", "E0", "R0", "cR2", "a2", "a4") and value <= 0:
                raise ValueError(f"{key} must be positive")
        if self.params["b"] < 0:
            raise ValueError("b must be non-negative")

    def to_tcl(self) -> str:
        """Return the Steel02 command in OpenSees argument order."""
        keys = ("Fy", "E0", "b", "R0", "cR1", "cR2", "a1", "a2", "a3", "a4")
        args = " ".join(str(self.params[key]) for key in keys)
        return f"uniaxialMaterial Steel02 {self._require_tag()} {args}; # {self.user_name}"

    def export(self, out: ModelFileGroup) -> None:
        """Write the Steel02 parameters to a FemoraX uniaxial material group.

        Args:
            out: Destination material group.
        """
        out.attributes(type="Steel02", **self.params)
