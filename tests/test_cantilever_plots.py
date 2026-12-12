"""Check the published cantilever data on machines with FemoraX."""

import os
from pathlib import Path
import subprocess
import sys
import unittest

from femora.io.run_model import _executable
from femora.runtime import RuntimeSetupError


class CantileverPlots(unittest.TestCase):
    def test_published_results(self):
        try:
            _executable()
        except RuntimeSetupError as error:
            if os.environ.get("FEMORA_FEMORAX"):
                raise
            self.skipTest(str(error))

        root = Path(__file__).resolve().parents[1]
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join([str(root / "src"), *sys.path])
        subprocess.run(
            [sys.executable, str(root / "scripts/cantilever_plots.py"), "--check"],
            env=env,
            check=True,
        )
