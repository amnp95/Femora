"""Shared command line for documentation plot generators."""

import argparse
import json
import os
from pathlib import Path
import runpy
import tempfile


def publish(source, destination, plot_data):
    """Run a tutorial in isolation and publish validated, reduced series.

    Args:
        source: Absolute path to the example script.
        destination: Absolute path to the JSON snapshot.
        plot_data: Callback validating the script globals and returning plot data.
    """
    parser = argparse.ArgumentParser(description=f"Generate plots for {source.name}")
    parser.add_argument("--check", action="store_true", help="Fail if published data is stale")
    args = parser.parse_args()
    # Keep model files and recorder output out of the checkout.
    previous = Path.cwd()
    with tempfile.TemporaryDirectory() as folder:
        try:
            os.chdir(folder)
            plots = plot_data(runpy.run_path(str(source), run_name="__main__"))
        finally:
            os.chdir(previous)
    data = json.dumps(plots, allow_nan=False, separators=(",", ":")) + "\n"
    if args.check:
        if not destination.exists() or destination.read_text() != data:
            raise SystemExit("Stale plot data. Run the generator without --check")
    else:
        destination.write_text(data)
    print(f"{'Checked' if args.check else 'Updated'} {destination.name}")
