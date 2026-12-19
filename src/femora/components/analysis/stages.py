# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Optional, Sequence

import numpy as np

from femora.components.actions.action import UpdateMaterialStageToPlasticAction
from femora.components.analysis.algorithms import ModifiedNewtonAlgorithm, NewtonAlgorithm
from femora.components.analysis.analysis import Analysis
from femora.components.analysis.constraint_handlers import TransformationConstraintHandler
from femora.components.analysis.convergence_tests import EnergyIncrTest
from femora.components.analysis.integrators import LoadControlIntegrator, NewmarkIntegrator
from femora.components.analysis.numberers import ParallelRCMNumberer, RCMNumberer
from femora.components.analysis.systems import MumpsSystem, UmfpackSystem
from femora.core.action_base import Action

if TYPE_CHECKING:
    from femora.core.model import Model
    from femora.io.model_file import ModelFileGroup


class _PurposeStage(Action):
    """Shared part of the purpose stages: the OpenSees procedure and its override.

    A purpose stage states what a stage of the analysis is for; each backend
    decides how. FemoraX reads the stage itself from the model file; for
    OpenSees the stage writes a default procedure, documented on each stage,
    or the components given as ``opensees``.
    """

    def __init__(self, mesh_maker: "Model", opensees: Optional[Sequence[object]]) -> None:
        """Store the model and the OpenSees override.

        Args:
            mesh_maker: The parent Model instance.
            opensees: Process components (analyses and actions) whose Tcl
                replaces the default OpenSees procedure, in order.

        Raises:
            TypeError: If an override item has no ``to_tcl`` method.
        """
        self._mesh_maker = mesh_maker
        if opensees is None:
            self._opensees = None
        else:
            items = list(opensees) if isinstance(opensees, (list, tuple)) else [opensees]
            for item in items:
                if not callable(getattr(item, "to_tcl", None)):
                    raise TypeError(f"An OpenSees override item has no to_tcl method: {item!r}")
            self._opensees = items

    def to_tcl(self) -> str:
        """Render the stage's OpenSees procedure as Tcl.

        Returns:
            The Tcl of the ``opensees`` override when given, else the default
            procedure of the stage.
        """
        if self._opensees is not None:
            return "\n".join(item.to_tcl() for item in self._opensees)
        return self._default_tcl()

    def _default_tcl(self) -> str:
        """Return the default OpenSees procedure of the stage."""
        raise NotImplementedError

    def _solver(self) -> tuple:
        """Return the numberer and system of the default OpenSees procedures.

        A model partitioned for OpenSeesMP takes Mumps with ParallelRCM, as
        Femora's basin example; one partition takes UmfPack with RCM.
        """
        mesh = self._mesh_maker.assembled_mesh
        partitions = 1
        if mesh is not None and "Core" in mesh.cell_data:
            partitions = len(np.unique(np.asarray(mesh.cell_data["Core"])))
        if partitions > 1:
            return ParallelRCMNumberer(), MumpsSystem(icntl14=400, icntl7=7)
        return RCMNumberer(), UmfpackSystem()


class GravityStage(_PurposeStage):
    """Bring the model to rest under its permanent loads.

    The stage balances the model under the loads active at this point (element
    body forces and the active patterns), then holds them and sets the time to
    0. With ``plastic``, materials with an elastic stage are balanced first in
    it, then switched to their own law and balanced again.

    FemoraX balances by dynamic relaxation (the model file's ``gravity`` step;
    ``tolerance`` is the largest unbalanced force over the largest applied
    force). The default OpenSees procedure, after Femora's basin example: a
    static analysis (Transformation; UmfPack and RCM, or Mumps and ParallelRCM
    for a partitioned model; ModifiedNewton factored once; EnergyIncr 1e-8, 30
    iterations; LoadControl 0.1 for 10 steps); with ``plastic``, the material
    stage switched to plastic and 10 static steps of LoadControl 0 (ModifiedNewton,
    EnergyIncr 1e-5); then ``loadConst -time 0.0``.

    Tcl form:
        The default procedure above, or the ``opensees`` override's Tcl.

    Example:
        ```python
        from femora.core.model import Model

        model = Model()
        model.process.add_step(model.analysis.gravity(), "The soil at rest")
        ```
    """

    __doc_controls__ = {
        "show_docstring_attributes": True,
        "members": ["__init__"],
    }

    def __init__(
        self,
        mesh_maker: "Model",
        plastic: bool = True,
        tolerance: Optional[float] = None,
        opensees: Optional[Sequence[object]] = None,
    ) -> None:
        """Create a gravity stage.

        Args:
            mesh_maker: The parent Model instance.
            plastic: Switch materials with an elastic stage to their own law
                after the first balance, and balance again.
            tolerance: FemoraX's largest unbalanced force over the largest
                applied force, in (0, 1); FemoraX's default (1e-5) when None.
            opensees: Process components whose Tcl replaces the default
                OpenSees procedure.

        Raises:
            ValueError: If ``tolerance`` is not in (0, 1).
        """
        super().__init__(mesh_maker, opensees)
        if tolerance is not None and not 0.0 < float(tolerance) < 1.0:
            raise ValueError("tolerance must be in (0, 1)")
        self.plastic = bool(plastic)
        self.tolerance = None if tolerance is None else float(tolerance)

    def _default_tcl(self) -> str:
        """Return the default OpenSees procedure of the gravity stage."""
        numberer, system = self._solver()
        lines = ["# A gravity stage (model.analysis.gravity): Femora's default OpenSees procedure"]
        lines.append(
            Analysis(
                name="gravity",
                analysis_type="Static",
                constraint_handler=TransformationConstraintHandler(),
                numberer=numberer,
                system=system,
                algorithm=ModifiedNewtonAlgorithm(factor_once=True),
                test=EnergyIncrTest(tol=1.0e-8, max_iter=30),
                integrator=LoadControlIntegrator(incr=0.1),
                num_steps=10,
            ).to_tcl()
        )
        if self.plastic:
            switch = UpdateMaterialStageToPlasticAction(self._mesh_maker).to_tcl().strip()
            if switch:
                lines.append(switch)
                lines.append(
                    Analysis(
                        name="gravity_plastic",
                        analysis_type="Static",
                        constraint_handler=TransformationConstraintHandler(),
                        numberer=numberer,
                        system=system,
                        algorithm=ModifiedNewtonAlgorithm(),
                        test=EnergyIncrTest(tol=1.0e-5, max_iter=30),
                        integrator=LoadControlIntegrator(incr=0.0),
                        num_steps=10,
                    ).to_tcl()
                )
        lines.append("loadConst -time 0.0")
        return "\n".join(lines)

    def export(self, out: "ModelFileGroup") -> None:
        """Write this stage as a step of a FemoraX model file's process.

        Args:
            out: Group ``/process/<index>`` of the model file.
        """
        out.attributes(kind="gravity", plastic=self.plastic, tolerance=self.tolerance)


class StaticStage(_PurposeStage):
    """Apply loads slowly, in equal steps (a pushover, a surcharge).

    The stage advances the pseudo-time by 1 in ``steps`` equal steps, the
    active patterns following their own time series; the loads held before it
    stay, and the loads are held after it (the time stays).

    FemoraX solves each step by Newton with its matrix-free Krylov solve, or by
    dynamic relaxation with ``solution="relaxation"`` (the model file's
    ``static`` step; ``tolerance`` is the largest unbalanced force over the
    largest force applied so far at which a step has converged). The default
    OpenSees procedure: a static analysis
    (Transformation; UmfPack and RCM, or Mumps and ParallelRCM for a partitioned
    model; Newton; EnergyIncr 1e-8, 30 iterations; LoadControl 1 / steps for
    ``steps`` steps, with Femora's retries), then ``loadConst``.

    Tcl form:
        The default procedure above, or the ``opensees`` override's Tcl.

    Example:
        ```python
        from femora.core.model import Model

        model = Model()
        model.process.add_step(model.analysis.static(steps=20), "Push")
        ```
    """

    __doc_controls__ = {
        "show_docstring_attributes": True,
        "members": ["__init__"],
    }

    def __init__(
        self,
        mesh_maker: "Model",
        steps: int,
        solution: Optional[str] = None,
        tolerance: Optional[float] = None,
        opensees: Optional[Sequence[object]] = None,
    ) -> None:
        """Create a static stage.

        Args:
            mesh_maker: The parent Model instance.
            steps: Number of equal load steps, at least 1.
            solution: FemoraX's solution of each step, ``"newton"`` (its
                default when None) or ``"relaxation"``.
            tolerance: FemoraX's largest unbalanced force over the largest
                force applied so far at which a step has converged, in (0, 1);
                FemoraX's default (1e-8 with Newton, 1e-5 with relaxation) when
                None.
            opensees: Process components whose Tcl replaces the default
                OpenSees procedure.

        Raises:
            ValueError: If ``steps`` is below 1, ``solution`` is unknown, or
                ``tolerance`` is not in (0, 1).
        """
        super().__init__(mesh_maker, opensees)
        if isinstance(steps, bool) or int(steps) != steps or int(steps) < 1:
            raise ValueError("steps must be an integer of at least 1")
        if solution is not None and solution not in ("newton", "relaxation"):
            raise ValueError("solution must be 'newton' or 'relaxation'")
        if tolerance is not None and not 0.0 < float(tolerance) < 1.0:
            raise ValueError("tolerance must be in (0, 1)")
        self.steps = int(steps)
        self.solution = solution
        self.tolerance = None if tolerance is None else float(tolerance)

    def _default_tcl(self) -> str:
        """Return the default OpenSees procedure of the static stage."""
        numberer, system = self._solver()
        analysis = Analysis(
            name="static",
            analysis_type="Static",
            constraint_handler=TransformationConstraintHandler(),
            numberer=numberer,
            system=system,
            algorithm=NewtonAlgorithm(),
            test=EnergyIncrTest(tol=1.0e-8, max_iter=30),
            integrator=LoadControlIntegrator(incr=1.0 / self.steps),
            num_steps=self.steps,
        )
        return "\n".join(
            [
                "# A static stage (model.analysis.static): Femora's default OpenSees procedure",
                analysis.to_tcl(),
                "loadConst",
            ]
        )

    def export(self, out: "ModelFileGroup") -> None:
        """Write this stage as a step of a FemoraX model file's process.

        Args:
            out: Group ``/process/<index>`` of the model file.
        """
        out.attributes(kind="static", steps=self.steps, solution=self.solution, tolerance=self.tolerance)


class DynamicStage(_PurposeStage):
    """Run the model in time, from the current time to ``final_time``.

    FemoraX runs the explicit scheme by default, ExplicitDifference at
    ``safety`` times the stable step it computes, or with ``scheme="implicit"``
    Newmark (average acceleration) with Newton at ``dt`` (the model file's
    ``dynamic`` step). The default OpenSees procedure: a transient analysis
    (Transformation; UmfPack and RCM, or Mumps and ParallelRCM for a partitioned
    model; Newton; EnergyIncr 1e-8, 30 iterations; Newmark with gamma 1/2 and
    beta 1/4; Femora's retries, then up to 3 levels of 2 substeps) at ``dt``,
    or when ``dt`` is not given at the smallest time step of the model's
    records (the Path series of its uniform excitations, the time step of its
    H5DRM files).

    Tcl form:
        The default procedure above, or the ``opensees`` override's Tcl.

    Example:
        ```python
        from femora.core.model import Model

        model = Model()
        stage = model.analysis.dynamic(final_time=20.0, dt=0.005)
        model.process.add_step(stage, "Shake")
        ```
    """

    __doc_controls__ = {
        "show_docstring_attributes": True,
        "members": ["__init__"],
    }

    def __init__(
        self,
        mesh_maker: "Model",
        final_time: float,
        scheme: str = "explicit",
        dt: Optional[float] = None,
        safety: Optional[float] = None,
        opensees: Optional[Sequence[object]] = None,
    ) -> None:
        """Create a dynamic stage.

        Args:
            mesh_maker: The parent Model instance.
            final_time: The time at which the stage ends.
            scheme: FemoraX's scheme, ``"explicit"`` or ``"implicit"``.
            dt: Time step: FemoraX's for the implicit scheme (required there),
                and the default OpenSees procedure's.
            safety: FemoraX's explicit step as a fraction of the stable step, in
                (0, 1]; FemoraX's default (0.9) when None. Explicit scheme only.
            opensees: Process components whose Tcl replaces the default
                OpenSees procedure.

        Raises:
            ValueError: If a value is out of range, ``scheme`` is unknown, the
                implicit scheme has no ``dt``, or ``safety`` is given with the
                implicit scheme.
        """
        super().__init__(mesh_maker, opensees)
        if not math.isfinite(float(final_time)):
            raise ValueError("final_time must be finite")
        if scheme not in ("explicit", "implicit"):
            raise ValueError("scheme must be 'explicit' or 'implicit'")
        if dt is not None and not float(dt) > 0.0:
            raise ValueError("dt must be greater than 0")
        if scheme == "implicit" and dt is None:
            raise ValueError("the implicit scheme needs dt")
        if safety is not None:
            if scheme != "explicit":
                raise ValueError("safety applies to the explicit scheme only")
            if not 0.0 < float(safety) <= 1.0:
                raise ValueError("safety must be in (0, 1]")
        self.final_time = float(final_time)
        self.scheme = scheme
        self.dt = None if dt is None else float(dt)
        self.safety = None if safety is None else float(safety)

    def record_dt(self) -> Optional[float]:
        """Return the smallest time step of the model's records.

        Returns:
            The smallest ``dt`` of the Path time series of the model's uniform
            excitations (their ``dt``, or their times given inline or by
            ``fileTime``) and of its H5DRM files (``DRM_Metadata/dt``), or None
            when no record gives one.
        """
        from femora.components.pattern.h5drm_pattern import H5DRMPattern
        from femora.components.pattern.uniform_excitation import UniformExcitation

        steps = []
        for pattern in self._mesh_maker.pattern.get_all().values():
            if isinstance(pattern, UniformExcitation):
                series = pattern.time_series
                times = None
                if getattr(series, "dt", None) is not None:
                    steps.append(float(series.dt))
                elif getattr(series, "time", None):
                    times = np.asarray(series.time, dtype=float)
                elif getattr(series, "fileTime", None):
                    try:
                        times = np.loadtxt(series.fileTime, dtype=float).ravel()
                    except OSError:
                        pass
                if times is not None and times.size > 1:
                    steps.append(float(np.min(np.diff(times))))
            elif isinstance(pattern, H5DRMPattern):
                try:
                    import h5py

                    with h5py.File(pattern.filepath, "r") as f:
                        steps.append(float(np.asarray(f["DRM_Metadata/dt"]).ravel()[0]))
                except (OSError, KeyError):
                    pass
        return min(steps) if steps else None

    def _default_tcl(self) -> str:
        """Return the default OpenSees procedure of the dynamic stage.

        Raises:
            ValueError: If no ``dt`` was given and no record gives one.
        """
        dt = self.dt if self.dt is not None else self.record_dt()
        if dt is None:
            raise ValueError(
                "The dynamic stage's OpenSees procedure needs a time step: give dt, "
                "or a record with one (a Path series with dt or times, an H5DRM file)"
            )
        numberer, system = self._solver()
        analysis = Analysis(
            name="dynamic",
            analysis_type="Transient",
            constraint_handler=TransformationConstraintHandler(),
            numberer=numberer,
            system=system,
            algorithm=NewtonAlgorithm(),
            test=EnergyIncrTest(tol=1.0e-8, max_iter=30),
            integrator=NewmarkIntegrator(gamma=0.5, beta=0.25),
            dt=dt,
            final_time=self.final_time,
            num_sublevels=3,
            num_substeps=2,
        )
        return "\n".join(
            ["# A dynamic stage (model.analysis.dynamic): Femora's default OpenSees procedure", analysis.to_tcl()]
        )

    def export(self, out: "ModelFileGroup") -> None:
        """Write this stage as a step of a FemoraX model file's process.

        Args:
            out: Group ``/process/<index>`` of the model file.
        """
        out.attributes(
            kind="dynamic",
            final_time=self.final_time,
            scheme=self.scheme,
            dt=self.dt if self.scheme == "implicit" else None,
            safety=self.safety,
        )
