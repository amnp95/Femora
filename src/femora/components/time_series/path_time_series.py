# =============================================================================
# Femora: Fast Efficient Meta-modeling for OpenSees-based Resilience Analysis
# Copyright 2026 Amin Pakzad and Pedro Arduino
# Developed at the UW Geotechnical Lab
# SPDX-License-Identifier: Apache-2.0
# =============================================================================

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, List, Optional, Sequence, Union

from femora.components.time_series._helpers import as_bool, as_float, parse_float_list
from femora.core.time_series_base import TimeSeries

if TYPE_CHECKING:
    from femora.io.model_file import ModelFileGroup


class PathTimeSeries(TimeSeries):
    """Path-based time series for recorded or tabulated histories.

    This time series represents user-defined path data for dynamic loading or
    ground-motion records. Values may be supplied inline or from a file, and
    time may be defined through a constant ``dt``, inline time values, or a
    time file.

    Tcl form:
        ``timeSeries Path <tag> <-dt dt | -time {...} | -fileTime file>
        <-values {...} | -filePath file> [options...]``

    Note:
        - ``PathTimeSeries`` is the usual input for acceleration histories passed
          to ``model.ground_motion.plain(...)`` or uniform excitation patterns.
        - Exactly one value source and exactly one time source must be provided.

    Example:
        ```python
        from femora.core.model import Model

        model = Model()
        accel = model.time_series.path(
            dt=0.01,
            values=[0.0, 0.1, -0.05, 0.0],
            factor=1.0,
        )
        gm = model.ground_motion.plain(accel=accel)
        print(accel.tag, gm.tag)
        ```
    """

    __doc_controls__ = {
        "show_docstring_attributes": True,
        "members": ["__init__"],
    }

    def __init__(
        self,
        dt: Optional[float] = None,
        values: Optional[Union[str, Sequence[float]]] = None,
        filePath: Optional[str] = None,
        factor: float = 1.0,
        useLast: bool = False,
        prependZero: bool = False,
        startTime: float = 0.0,
        time: Optional[Union[str, Sequence[float]]] = None,
        fileTime: Optional[str] = None,
    ):
        """Create a path time series.

        Args:
            dt: Constant time step. Mutually exclusive with ``time`` and
                ``fileTime``.
            values: Inline path values as a sequence or comma-separated string.
                Mutually exclusive with ``filePath``.
            filePath: File containing path values. Mutually exclusive with
                ``values``.
            factor: Scale factor applied to values.
            useLast: Whether OpenSees should hold the final value after the
                path ends.
            prependZero: Whether OpenSees should prepend a zero value.
            startTime: Start time offset.
            time: Inline time values. Mutually exclusive with ``dt`` and
                ``fileTime``.
            fileTime: File containing time values. Mutually exclusive with
                ``dt`` and ``time``.

        Raises:
            ValueError: If exactly one value source and exactly one time source
                are not provided, or if supplied values are invalid.
        """
        super().__init__("Path")

        sources = sum(item is not None for item in (values, filePath))
        if sources != 1:
            raise ValueError("Exactly one of values or filePath must be provided")

        time_sources = sum(item is not None for item in (dt, time, fileTime))
        if time_sources != 1:
            raise ValueError("Exactly one of dt, time or fileTime must be provided")

        self.dt = None if dt is None else as_float(dt, "dt")
        if self.dt is not None and self.dt <= 0:
            raise ValueError("dt must be greater than 0")

        self.values = parse_float_list(values, "values")
        self.filePath = None if filePath is None else str(filePath)
        self.factor = as_float(factor, "factor")
        self.useLast = as_bool(useLast, "useLast")
        self.prependZero = as_bool(prependZero, "prependZero")
        self.startTime = as_float(startTime, "startTime")
        self.time = parse_float_list(time, "time")
        self.fileTime = None if fileTime is None else str(fileTime)

    def to_tcl(self) -> str:
        """Render this time series as an OpenSees Tcl command.

        Returns:
            str: Tcl ``timeSeries Path`` command for this object.

        Raises:
            ValueError: If this time series has not been added to a manager.
        """
        cmd = f"timeSeries Path {self._require_tag()}"
        if self.dt is not None:
            cmd += f" -dt {self.dt}"
        if self.filePath is not None:
            cmd += f" -filePath {self.filePath}"
        elif self.values is not None:
            cmd += f" -values {{{' '.join(map(str, self.values))}}}"
        if self.time is not None:
            cmd += f" -time {{{' '.join(map(str, self.time))}}}"
        if self.fileTime is not None:
            cmd += f" -fileTime {self.fileTime}"
        if self.factor != 1.0:
            cmd += f" -factor {self.factor}"
        if self.useLast:
            cmd += " -useLast"
        if self.prependZero:
            cmd += " -prependZero"
        if self.startTime != 0.0:
            cmd += f" -startTime {self.startTime}"
        return cmd

    def export(self, out: ModelFileGroup) -> None:
        """Write this time series into its group of a FemoraX model file.

        Values and times are stored in the model file, including those that
        come from ``filePath`` and ``fileTime``, so the model file does not
        depend on those files.

        Args:
            out: Group ``/time_series/<tag>`` of the model file.

        Raises:
            ValueError: If ``startTime`` is not zero, which the model file
                cannot express.
            OSError: If a value or time file cannot be read.
        """
        if self.startTime != 0.0:
            raise ValueError(
                f"Path time series {self.tag}: startTime {self.startTime} cannot be expressed "
                "in a FemoraX model file"
            )
        values = self.values if self.filePath is None else _read_numbers(self.filePath)
        out.attributes(
            type="Path",
            factor=self.factor,
            dt=self.dt,
            use_last=True if self.useLast else None,
            prepend_zero=True if self.prependZero else None,
        )
        if self.dt is None:
            times = self.time if self.fileTime is None else _read_numbers(self.fileTime)
            out.dataset("time", times, "float64")
        out.dataset("values", values, "float64")


def _read_numbers(file_path: str) -> List[float]:
    """Read the whitespace-separated numbers of a value or time file.

    The file is read as OpenSees reads ``-filePath`` and ``-fileTime``: every
    number in order, whatever the number of numbers per line. A relative path
    is resolved against the current working directory.

    Args:
        file_path: Path of the file.

    Returns:
        list[float]: The numbers in the file.

    Raises:
        OSError: If the file cannot be read.
        ValueError: If the file holds text that is not a number.
    """
    return [float(token) for token in Path(file_path).read_text(encoding="utf-8").split()]
