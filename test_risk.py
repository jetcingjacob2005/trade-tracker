import unittest
from risk import fifo_pnl, var_es, kupiec


class RiskTests(unittest.TestCase):
    def test_fifo_long(self):
        trades = [("BUY", 10, 100), ("BUY", 10, 120), ("SELL", 15, 130)]
        self.assertEqual(fifo_pnl(trades, 140), (350, 100))

    def test_fifo_flip_to_short(self):
        self.assertEqual(fifo_pnl([("BUY", 5, 100), ("SELL", 8, 110)], 90), (50, 60))

    def test_var_and_es(self):
        self.assertEqual(var_es([-x for x in range(1, 101)]), (96, 98))

    def test_kupiec(self):
        self.assertAlmostEqual(kupiec(5, 100), 0)
        self.assertGreater(kupiec(20, 100), 3.841)


if __name__ == "__main__":
    unittest.main()
