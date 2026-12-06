"""Cash and signed share accounting. A short position has negative units."""
from dataclasses import dataclass, field


@dataclass
class Account:
    cash: float
    shares: dict = field(default_factory=dict)
    receivables: dict = field(default_factory=dict)

    basis: dict = field(default_factory=dict)

    def unrealized(self, marks):
        return sum(q*(marks[s]-self.basis[s]) for s,q in self.shares.items())

    def fill(self, symbol, quantity, price, fee):
        old=self.shares.get(symbol,0.0)
        if old*quantity>=0:
            self.basis[symbol]=(abs(old)*self.basis.get(symbol,0.0)+abs(quantity)*price)/abs(old+quantity)
        elif abs(quantity)>abs(old):
            self.basis[symbol]=price
        self.cash -= quantity * price + fee
        self.shares[symbol] = self.shares.get(symbol, 0.0) + quantity
        if abs(self.shares[symbol]) < 1e-10:
            del self.shares[symbol]
            self.basis.pop(symbol,None)

    def equity(self, marks):
        return self.cash + sum(self.receivables.values()) + sum(
            q * marks[s] for s, q in self.shares.items())

    def split(self, symbol, ratio):
        if symbol in self.shares:
            self.shares[symbol] *= ratio
            self.basis[symbol] /= ratio

    def dividend(self, symbol, amount, payment):
        entitlement = self.shares.get(symbol, 0) * amount
        self.receivables[payment] = self.receivables.get(payment, 0) + entitlement
        return entitlement

    def settle(self, session):
        cash = self.receivables.pop(session, 0)
        self.cash += cash
        return cash

    def borrow(self, marks, annual, days):
        cost = sum(-q * marks[s] for s, q in self.shares.items() if q < 0) * annual * days / 365
        self.cash -= cost
        return cost
