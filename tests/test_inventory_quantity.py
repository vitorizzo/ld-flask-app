import unittest

from tools.inventory_quantity import parse_quantity


class InventoryQuantityTest(unittest.TestCase):
    def test_mixed_pallets(self):
        for text in ("3x84x6 + 4x100x6 + 21x6 + 10x6 + 3 + 1",
                     "1 + 10*6 + 3X84×6 + 3 + 21 x 6 + 4*100*6"):
            q = parse_quantity(text)
            self.assertEqual(q, dict(formula_quantita=text, quantita_inserita=4102,
                                     num_pedane=7, num_cartoni=31, num_pezzi_sciolti=4,
                                     cpp=None, ppc=6))

    def test_single_terms(self):
        self.assertEqual(parse_quantity("7")["num_pezzi_sciolti"], 7)
        self.assertEqual(parse_quantity("2*6")["num_cartoni"], 2)
        self.assertEqual(parse_quantity("1x84x6")["cpp"], 84)
        self.assertEqual(parse_quantity("1x84x6")["ppc"], 6)
        self.assertIsNone(parse_quantity("2x6+1x12")["ppc"])

    def test_invalid(self):
        for text in ("", "1+", "2**3", "-2", "0", "1 2", "1.5", "1x2x3x4", "2147483647+1"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_quantity(text)
