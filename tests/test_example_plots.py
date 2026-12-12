"""Check the published example data on machines with FemoraX."""

import os
from pathlib import Path
import subprocess
import sys
import unittest

from femora.io.run_model import _executable
from femora.runtime import RuntimeSetupError


class ExamplePlots(unittest.TestCase):
    def test_cantilever(self):
        self.check_results("cantilever")

    def test_steel02(self):
        self.check_results("steel02")

    def test_soil_column(self):
        self.check_results("soil_column")

    def check_results(self, example):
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
            [sys.executable, str(root / f"scripts/{example}_plots.py"), "--check"],
            env=env,
            check=True,
        )
