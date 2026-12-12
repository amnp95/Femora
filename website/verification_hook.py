"""Publish linked verification source from the same checkout as the docs."""

from pathlib import Path

from mkdocs.structure.files import File


def on_files(files, config):
    """Expose the soil column comparison as plain text without executing it."""
    root = Path(__file__).resolve().parents[1]
    script = root / "examples/verification/layered_elastic_soil_column.py"
    files.append(File.generated(
        config, f"assets/verification/{script.name}.txt", abs_src_path=str(script),
    ))
