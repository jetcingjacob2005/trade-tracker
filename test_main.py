import os
import tempfile
import unittest

os.environ["TRADES_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
import main


class PositionTests(unittest.TestCase):
    def setUp(self):
        with main.database() as db:
            db.execute("DELETE FROM trades")

    def add(self, side, quantity, price):
        return main.add_trade(main.Trade(commodity_id=1, side=side, quantity=quantity, price=price))

    def test_position_and_profit(self):
        self.add("BUY", 10, 6000)
        self.add("SELL", 4, 7500)
        gold = main.positions()[0]
        self.assertEqual(gold["net_quantity"], 6)
        self.assertEqual(gold["profit_loss"], 12000)

    def test_limit_warning(self):
        self.add("BUY", 101, 7000)
        self.assertTrue(main.positions()[0]["over_limit"])

    def test_delete(self):
        trade = self.add("BUY", 1, 7000)
        main.delete_trade(trade["id"])
        self.assertEqual(main.list_trades(), [])

    def test_rejects_negative_quantity(self):
        with self.assertRaises(ValueError):
            self.add("BUY", -1, 7000)


if __name__ == "__main__":
    unittest.main()
