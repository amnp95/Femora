# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

"""Uniaxial Concrete02 material wrapping OpenSees ``Concrete02``."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict

from femora.core.material_base import Material

if TYPE_CHECKING:
    from femora.io.model_file import ModelFileGroup


class Concrete02Material(Material):
    """Concrete with linear tension softening (Kent-Scott-Park in compression).

    Implements the OpenSees ``Concrete02`` law for fiber sections: a parabolic
    compression envelope up to ``fc`` at ``epsc0``, linear softening to the
    crushing strength ``fcu`` at ``epscu``, and a tensile branch of strength
    ``ft`` softening with slope ``Ets``. Unloading in compression follows the
    ratio ``rat`` between the unloading slope at ``epscu`` and the initial
    slope. OpenSees takes the compressive values as negative whatever sign
    they are given with.

    Tcl form:
        ``uniaxialMaterial Concrete02 <tag> fc epsc0 fcu epscu [rat ft Ets]; #``

    Note:
        - ``rat``, ``ft`` and ``Ets`` are written only when all three are
          given; OpenSees then uses 0.1, ``0.1 |fc|`` and ``0.1 fc / epsc0``.
        - Stray keyword arguments are ignored to keep factory calls forward
          compatible.

    Attributes:
        params: Holds ``fc``, ``epsc0``, ``fcu``, ``epscu`` and optional
            ``rat``, ``ft``, ``Ets``.

    Example:
        ```python
        from femora.core.model import Model

        model = Model()
        concrete = model.material.uniaxial.concrete02(
            user_name="core",
            fc=-34.5e3,
            epsc0=-0.002,
            fcu=-6.9e3,
            epscu=-0.02,
        )
        print(concrete.tag)
        ```
    """

    __doc_controls__ = {
        "show_docstring_attributes": True,
        "members": ["__init__"],
    }

    def __init__(
        self,
        user_name: str = "Unnamed",
        *,
        fc: float | None = None,
        epsc0: float | None = None,
        fcu: float | None = None,
        epscu: float | None = None,
        rat: float | None = None,
        ft: float | None = None,
        Ets: float | None = None,
        **_: Any,
    ) -> None:
        """Validate the compression envelope and the optional tension branch.

        Args:
            user_name: Unique Femora and OpenSees material label surfaced in Tcl.
            fc: Compressive strength, nonzero.
            epsc0: Strain at the compressive strength, nonzero.
            fcu: Crushing (residual) strength.
            epscu: Strain at the crushing strength.
            rat: Ratio between the unloading slope at ``epscu`` and the
                initial slope, non-negative.
            ft: Tensile strength, non-negative.
            Ets: Tension softening stiffness, non-negative.
            **_: Ignored keyword cushioning.

        Raises:
            ValueError: If ``fc``, ``epsc0``, ``fcu`` or ``epscu`` is missing.
            ValueError: If a numeric parameter cannot be converted correctly.
            ValueError: If ``fc`` or ``epsc0`` is zero, or an optional value is negative.
            ValueError: If only part of ``rat``, ``ft`` and ``Ets`` is provided.
        """
        params: Dict[str, float] = {}
        required = {"fc": fc, "epsc0": epsc0, "fcu": fcu, "epscu": epscu}
        for key, value in required.items():
            if value is None:
                raise ValueError(f"Concrete02 requires '{key}'.")
            try:
                params[key] = float(value)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Invalid value for '{key}'. Must be numeric.") from exc
        for key in ("fc", "epsc0"):
            if params[key] == 0.0:
                raise ValueError(f"'{key}' must be nonzero.")

        optional = {"rat": rat, "ft": ft, "Ets": Ets}
        provided = {k: v for k, v in optional.items() if v is not None}
        if len(provided) not in (0, 3):
            raise ValueError("If specifying the tension branch, provide all of rat, ft, Ets.")
        for key, value in provided.items():
            try:
                vf = float(value)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Invalid value for '{key}'. Must be numeric.") from exc
            if vf < 0:
                raise ValueError(f"'{key}' must be non-negative.")
            params[key] = vf

        super().__init__("uniaxialMaterial", "Concrete02", user_name)
        self.params = params

    def to_tcl(self) -> str:
        """Emit ``Concrete02`` with the optional tension branch.

        Returns:
            str: Tcl text including ``fc epsc0 fcu epscu`` and ``rat ft Ets``
            when all three were supplied at construction.

        Raises:
            ValueError: If the material has not been registered with a manager.
        """
        p = self.params
        parts = [self.material_type, "Concrete02", str(self._require_tag())]
        parts.extend(str(p[k]) for k in ("fc", "epsc0", "fcu", "epscu"))
        if all(k in p for k in ("rat", "ft", "Ets")):
            parts.extend(str(p[k]) for k in ("rat", "ft", "Ets"))
        return " ".join(parts) + f"; # {self.user_name}"

    def export(self, out: ModelFileGroup) -> None:
        """Write this material into its group of a FemoraX model file.

        The tension branch is written only when all three of its values were
        given, as in the Tcl command.

        Args:
            out: Group ``/materials/uniaxial/<tag>`` of the model file.
        """
        p = self.params
        out.attributes(type="Concrete02", fc=p["fc"], epsc0=p["epsc0"], fcu=p["fcu"], epscu=p["epscu"])
        if all(k in p for k in ("rat", "ft", "Ets")):
            out.attributes(rat=p["rat"], ft=p["ft"], Ets=p["Ets"])


__all__ = ["Concrete02Material"]
