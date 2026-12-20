"""Check the public hardware report without requiring a solver installation."""

import io
import subprocess
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import femora as fm
from femora._info import _solver_summary
from femora.runtime import RuntimeSetupError


class InfoTests(unittest.TestCase):
    def test_serial_legacy(self):
        report = _solver_summary(
            "FemoraX 1\nexecution spaces: Serial\ndefault space: Serial (concurrency 1, SIMD width 1)"
        )
        self.assertIn("1 thread (Serial)", report)
        self.assertIn("MPI support    unknown", report)

    def test_openmp(self):
        report = _solver_summary(
            "FemoraX 1\nexecution spaces: Serial OpenMP\n"
            "default space: OpenMP (concurrency 4, SIMD width 1)\nMPI: disabled"
        )
        self.assertIn("4 threads (OpenMP)", report)
        self.assertIn("None in this build", report)
        self.assertIn("disabled", report)

    def test_thread_pinning(self):
        output = (
            "FemoraX 1\nexecution spaces: Serial OpenMP\n"
            "default space: OpenMP (concurrency 4, SIMD width 1)\nMPI: disabled\n"
        )
        report = _solver_summary(
            output + "thread pinning: off (for the best speed on large servers: "
            "OMP_PROC_BIND=spread OMP_PLACES=threads)"
        )
        self.assertIn("Thread pinning off\n", report)
        report = _solver_summary(output + "thread pinning: spread, places threads")
        self.assertIn("Thread pinning spread, places threads\n", report)
        self.assertNotIn("Thread pinning", _solver_summary(output))

    def test_cuda(self):
        report = _solver_summary(
            "FemoraX 1\nexecution spaces: OpenMP Cuda\n"
            "default space: Cuda (concurrency 65536, SIMD width 1)\nMPI: enabled"
        )
        self.assertIn("Cuda", report)
        self.assertIn("MPI support    enabled", report)
        self.assertNotIn("65536", report)

    def test_unknown_output(self):
        self.assertIn("unrecognized", _solver_summary("unexpected"))

    @patch("femora._info._query", return_value="")
    def test_missing_solver(self, query):
        with patch("femora._info._executable", side_effect=RuntimeSetupError("missing")):
            with redirect_stdout(io.StringIO()) as out:
                fm.info()
        self.assertIn("Logical CPUs", out.getvalue())
        self.assertIn("FemoraX unavailable", out.getvalue())

    @patch("femora._info._query", return_value="")
    def test_timeout(self, query):
        with patch("femora._info._executable", return_value="solver"):
            with patch("subprocess.run", side_effect=subprocess.TimeoutExpired("solver", 15)):
                with redirect_stdout(io.StringIO()) as out:
                    fm.info()
        self.assertIn("did not respond", out.getvalue())
