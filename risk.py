"""Pure-Python risk analytics: FIFO P&L, historical VaR / Expected Shortfall, Kupiec backtest."""
import math
from collections import deque


def fifo_pnl(trades, market_price):
    """trades: (side, quantity, price) in entry order. Handles long and short positions."""
    lots, realized = deque(), 0.0  # each lot: [signed quantity, price]
    for side, qty, price in trades:
        signed = qty if side == "BUY" else -qty
        while lots and signed and lots[0][0] * signed < 0:
            lot_qty, lot_price = lots[0]
            matched = min(abs(signed), abs(lot_qty))
            direction = 1 if lot_qty > 0 else -1
            realized += direction * matched * (price - lot_price)
            lots[0][0] -= direction * matched
            signed += direction * matched
            if abs(lots[0][0]) < 1e-9:
                lots.popleft()
        if abs(signed) > 1e-9:
            lots.append([signed, price])
    unrealized = sum(q * (market_price - p) for q, p in lots)
    return realized, unrealized


def returns(prices):
    return [b / a - 1 for a, b in zip(prices, prices[1:])]


def var_es(pnl, confidence=0.95):
    """Historical VaR and Expected Shortfall, reported as positive losses."""
    losses = sorted((-x for x in pnl), reverse=True)
    k = max(1, int(len(losses) * (1 - confidence) + 1e-9))
    return max(0.0, losses[k - 1]), max(0.0, sum(losses[:k]) / k)


def kupiec(exceptions, n, p=0.05):
    """Likelihood-ratio test: does the observed breach rate match p? Chi-square, 1 df."""
    def log_likelihood(q):
        a = (n - exceptions) * math.log(1 - q) if n > exceptions else 0.0
        b = exceptions * math.log(q) if exceptions else 0.0
        return a + b
    return -2 * (log_likelihood(p) - log_likelihood(exceptions / n))


def backtest(rets, direction=1, window=100, confidence=0.95):
    """Rolling one-step-ahead VaR; each day uses only earlier data."""
    exceptions, n = 0, len(rets) - window
    if n <= 0:
        raise ValueError("Not enough price history")
    for i in range(window, len(rets)):
        var, _ = var_es([direction * r for r in rets[i - window:i]], confidence)
        exceptions += -direction * rets[i] > var
    lr = kupiec(exceptions, n, 1 - confidence)
    return {"days": n, "exceptions": exceptions, "kupiec_lr": round(lr, 3), "passes": lr < 3.841}
