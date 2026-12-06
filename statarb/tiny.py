"""Ten-session manual oracle using the production cash account."""
from .simulation.accounting import Account


def run(fee=0):
    account = Account(1000)
    ledger, fills, orders = [], [], []
    pending = None
    for day in range(10):
        marks = {"Y": 10 + int(day >= 4), "X": 20 - int(day >= 4)}
        if pending:
            for symbol, quantity in pending.items():
                account.fill(symbol, quantity, marks[symbol], fee)
                fills.append((day, symbol, quantity, marks[symbol]))
            pending = None
        if day in (1, 5):
            sign = 1 if day == 1 else -1
            pending = {"Y": 10 * sign, "X": -5 * sign}
            orders.extend((day, s, q) for s, q in pending.items())
        ledger.append((day, account.cash, account.equity(marks)))
    return orders, fills, ledger
