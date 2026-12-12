"""Build a local Apple Silicon wheel from a FemoraX CLI and its Conda libraries.

Run with the Python interpreter from the environment used to link the solver.
The source tree and the original executable remain unchanged.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def output(*args):
    return subprocess.check_output(args, text=True)


def bundle(executable, dest):
    """Copy the native dependency closure and give every image local install names."""
    dest.mkdir()
    lib = Path(sys.prefix) / "lib"
    pending = [executable]
    minimum = (11, 0)
    packages = {}
    for entry in (lib.parent / "conda-meta").glob("*.json"):
        package = json.loads(entry.read_text())
        for filename in package["files"]:
            if filename.endswith(".dylib"):
                packages[lib.parent / filename] = Path(package["link"]["source"])

    while pending:
        source = pending.pop()
        target = dest / source.name
        if target.exists():
            continue
        if output("lipo", "-archs", source).strip() != "arm64":
            raise ValueError(f"Expected an arm64 image: {source}")
        shutil.copy(source, target)
        target.chmod(0o755)
        edits = []
        if source != executable:
            edits.extend(["-id", "@loader_path/" + target.name])
            package = packages[source]
            notices = dest / "licenses" / package.name
            if not notices.exists():
                shutil.copytree(package / "info/licenses", notices)
        for line in output("otool", "-L", source).splitlines()[1:]:
            dep = line.strip().split(" (compatibility")[0]
            if dep.startswith(("/usr/lib/", "/System/Library/")):
                continue
            if not dep.startswith(("@rpath/", "@loader_path/", str(lib) + "/")):
                raise ValueError(f"Unexpected dependency {dep} in {source}")
            name = Path(dep).name
            if name != source.name:
                pending.append(lib / name)
                if dep != "@loader_path/" + name:
                    edits.extend(["-change", dep, "@loader_path/" + name])
        for cmd in output("otool", "-l", source).split("Load command"):
            if "cmd LC_RPATH" in cmd:
                edits.extend(["-delete_rpath", cmd.split("path ", 1)[1].split(" (offset")[0]])
            if "cmd LC_BUILD_VERSION" in cmd:
                version = cmd.split("minos ", 1)[1].split()[0]
                minimum = max(minimum, tuple(map(int, version.split(".")[:2])))
        if edits:
            subprocess.run(["install_name_tool", *edits, target], check=True)
        subprocess.run(["codesign", "--force", "--sign", "-", target], check=True)
    return f"macosx_{minimum[0]}_{minimum[1]}_arm64"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("--kokkos-license", required=True, type=Path)
    parser.add_argument("--dest", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    args.dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as directory:
        stage = Path(directory)
        for filename in ("pyproject.toml", "LICENSE", "README.md"):
            shutil.copy(ROOT / filename, stage)
        shutil.copytree(ROOT / "src/femora", stage / "src/femora", ignore=shutil.ignore_patterns("__pycache__"))
        subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-build-isolation", "--no-deps",
                        "--no-index", "--no-cache-dir", "."], cwd=stage, check=True)
        wheel = next(stage.glob("*.whl"))
        subprocess.run([sys.executable, "-m", "wheel", "unpack", wheel], cwd=stage, check=True)
        tree = stage / wheel.name.split("-py3-")[0]
        dest = tree / "femora/bin"
        platform = bundle(args.executable.resolve(), dest)
        shutil.copy(args.kokkos_license, dest / "licenses/Kokkos.txt")
        for entry in (Path(sys.prefix) / "conda-meta").glob("eigen-*.json"):
            pkg = Path(json.loads(entry.read_text())["link"]["source"])
            shutil.copytree(pkg / "info/licenses", dest / "licenses" / pkg.name)
        metadata = next(tree.glob("*.dist-info/WHEEL"))
        original = metadata.read_text()
        if "Tag: py3-none-any" not in original:
            raise ValueError("Expected a pure Python base wheel")
        metadata.write_text(original.replace("Root-Is-Purelib: true", "Root-Is-Purelib: false")
                            .replace("Tag: py3-none-any", f"Tag: py3-none-{platform}"))
        subprocess.run([sys.executable, "-m", "wheel", "pack", tree, "--dest-dir", args.dest], check=True)


if __name__ == "__main__":
    main()
