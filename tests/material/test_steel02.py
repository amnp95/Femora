"""Steel02 registration, validation and export contracts."""

import unittest
from unittest.mock import Mock

import femora as fm


class Steel02Test(unittest.TestCase):
    def test_exports(self):
        model = fm.Model()
        material = model.material.uniaxial.steel02(
            name="coupon", Fy=350, E0=200000, b=0.02,
            R0=18, cR1=0.9, cR2=0.2, a1=0.1, a2=2, a3=0.3, a4=4,
        )
        self.assertEqual(
            material.to_tcl(),
            f"uniaxialMaterial Steel02 {material.tag} 350.0 200000.0 0.02 18.0 0.9 0.2 0.1 2.0 0.3 4.0; # coupon",
        )
        group = Mock()
        material.export(group)
        group.attributes.assert_called_once_with(
            type="Steel02", Fy=350, E0=200000, b=0.02,
            R0=18, cR1=0.9, cR2=0.2, a1=0.1, a2=2, a3=0.3, a4=4,
        )

    def test_defaults(self):
        model = fm.Model()
        material = model.material.uniaxial.steel02(Fy=350, E0=200000, b=0.02)
        self.assertIn("0.02 15.0 0.925 0.15 0.0 1.0 0.0 1.0", material.to_tcl())

    def test_invalid_inputs(self):
        model = fm.Model()
        for key, value in [("Fy", 0), ("E0", -1), ("b", -1), ("cR1", float("nan")), ("R0", 0)]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                model.material.uniaxial.steel02(**{**dict(Fy=350, E0=200000, b=0.02), key: value})
