"""File-backed output descriptions for completed analyses."""

from __future__ import annotations

import json
import weakref
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any

from .building import BuildingResults, read_building_metadata
from .exceptions import ResultFormatError
from .result_set import ResultSet, open_results


@dataclass(frozen=True)
class RecorderOutput:
    """Describe a recorder without opening its files.

    Attributes:
        name: Unique name within this run.
        format: Reader registry key or external format identifier.
        paths: Ordered local paths, possibly on a mounted remote filesystem.
        responses: Requested field names, not an inventory of stored arrays.
        building_name: Name of the building for structural outputs.
        building_metadata: Saved structural index, read only on open.
    """

    __doc_controls__ = {"members": ["path", "open"]}

    name: str
    format: str
    paths: tuple[Path, ...]
    responses: tuple[str, ...]
    building_name: str | None = None
    building_metadata: Path | None = None

    @property
    def path(self) -> Path:
        """Return the sole output path. Use paths for partitioned output."""
        if len(self.paths) != 1:
            raise ValueError("This recorder has multiple files. Use .paths.")
        return self.paths[0]

    def open(self, *, partition: int | None = None, raw: bool = False, **options: Any) -> ResultSet | BuildingResults:
        """Open this output using the registered reader for its format.

        Args:
            partition: Optional zero-based file index to open in isolation.
            raw: Return a generic ResultSet even for a building recorder.
                Selecting one partition also returns a raw ResultSet.
            **options: Reader-specific options.

        Returns:
            BuildingResults for a saved building recorder, otherwise ResultSet.
            Use a context manager to close the underlying files.
        """
        paths = self.paths if partition is None else (self.paths[partition],)
        if self.building_metadata is None or raw or partition is not None:
            return open_results(paths, format=self.format, **options)
        metadata = read_building_metadata(self.building_metadata)
        results = open_results(paths, format=self.format, **options)
        try:
            return BuildingResults(results, metadata)
        except Exception:
            results.close()
            raise


@dataclass(frozen=True, eq=False)
class RunResults(Mapping):
    """A completed run indexed by name or by its original recorder objects.

    No mesh, response array, model or open file belongs to this mapping.
    Recorder object lookup is only available in the process that ran the model.

    Example:
        ```python
        results = model.run()
        with results["soil"].open() as soil:
            print(soil.number_of_steps)
        ```
    """

    __doc_controls__ = {"members": ["output_dir", "single", "open"]}

    manifest: Path
    solver: str
    model_file: Path
    log_file: Path
    elapsed_time: float
    recorders: Mapping[str, RecorderOutput]
    _names: weakref.WeakKeyDictionary = field(default_factory=weakref.WeakKeyDictionary, repr=False)

    @property
    def output_dir(self) -> Path:
        """Return the directory containing the manifest."""
        return self.manifest.parent

    def __iter__(self):
        return iter(self.recorders)

    def __len__(self):
        return len(self.recorders)

    def __getitem__(self, key):
        if not isinstance(key, str):
            try:
                key = self._names[key]
            except (TypeError, KeyError):
                raise KeyError("Use a recorder from this run or its name") from None
        return self.recorders[key]

    @property
    def single(self) -> RecorderOutput:
        """Return the only recorder, or raise if the choice is ambiguous."""
        if len(self) != 1:
            raise ValueError(f"Expected one recorder, found {len(self)}. Available names: {list(self)}")
        return next(iter(self.recorders.values()))

    def open(self, **options: Any) -> ResultSet | BuildingResults:
        """Open the sole recorder of a single-recorder simulation.

        Args:
            **options: Options forwarded to RecorderOutput.open.

        Returns:
            The recorder's result set.
        """
        return self.single.open(**options)


def load(manifest: str | Path) -> RunResults:
    """Read a version 1 run manifest without accessing any recorder files.

    Args:
        manifest: Path to results.json or the containing run directory.

    Returns:
        A mapping of recorder names to output descriptions.

    Raises:
        ResultFormatError: The manifest is malformed, unsupported or incomplete.

    Example:
        ```python
        run = fm.results.load("simulation/results.json")
        print(run["soil"].paths)
        ```
    """
    path = Path(manifest).resolve()
    if path.is_dir():
        path /= "results.json"
    root = path.parent
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["version"] != 1 or data["status"] != "completed":
            raise ResultFormatError(f"Unsupported or incomplete run manifest: {path}")
        outputs = {}
        for name, entry in data["recorders"].items():
            files = entry["paths"] if "paths" in entry else [entry["path"]]
            responses = entry.get("responses", [])
            if not (name and isinstance(files, list) and files
                    and all(isinstance(f, str) and f for f in files)
                    and isinstance(entry["format"], str) and entry["format"]
                    and isinstance(responses, list) and all(isinstance(r, str) for r in responses)):
                raise ValueError(f"Invalid recorder {name!r}")
            building = entry.get("building")
            label = index = None
            if building is not None:
                label, filename = building["name"], building["metadata"]
                if not (isinstance(label, str) and label and isinstance(filename, str) and filename):
                    raise ValueError(f"Invalid building metadata for {name!r}")
                index = root / filename
            outputs[name] = RecorderOutput(name, entry["format"], tuple(root / f for f in files),
                                           tuple(responses), label, index)
        return RunResults(path, data["solver"], root / data["model_file"], root / data["log_file"],
                          float(data["elapsed_time"]), MappingProxyType(outputs))
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise ResultFormatError(f"Invalid run manifest {path}: {exc}") from exc
