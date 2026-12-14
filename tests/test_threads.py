"""Per-run CPU thread selection."""

import os
import subprocess
import unittest
from unittest.mock import patch

from femora.io.run_model import _thread_environment
from femora.runtime import RuntimeSetupError


class ThreadTests(unittest.TestCase):
    def test_default_inherits_environment(self):
        self.assertIsNone(_thread_environment("solver", None))

    def test_invalid_counts(self):
        for count in (False, True, 0, -1, 2.5, "2"):
            with self.subTest(count=count), self.assertRaises(ValueError):
                _thread_environment("solver", count)

    @patch.dict(os.environ, OMP_NUM_THREADS="2")
    @patch("femora.io.run_model.subprocess.run")
    def test_override_is_local(self, run):
        run.return_value.stdout = "default space: OpenMP (concurrency 4, SIMD width 1)"
        env = _thread_environment("solver", 4)
        self.assertEqual(env["OMP_NUM_THREADS"], "4")
        self.assertEqual(run.call_args.kwargs["env"], env)
        self.assertEqual(os.environ["OMP_NUM_THREADS"], "2")

    @patch("femora.io.run_model.subprocess.run")
    def test_unavailable_counts(self, run):
        for space in ("OpenMP", "Serial", "Cuda"):
            run.return_value.stdout = f"default space: {space} (concurrency 1, SIMD width 1)"
            with self.subTest(space=space), self.assertRaises(RuntimeSetupError):
                _thread_environment("solver", 4)
        run.return_value.stdout = "default space: Serial (concurrency 1, SIMD width 1)"
        self.assertEqual(_thread_environment("solver", 1)["OMP_NUM_THREADS"], "1")

    @patch("femora.io.run_model.subprocess.run", side_effect=subprocess.TimeoutExpired("solver", 15))
    def test_failed_probe(self, run):
        with self.assertRaises(RuntimeSetupError):
            _thread_environment("solver", 4)
