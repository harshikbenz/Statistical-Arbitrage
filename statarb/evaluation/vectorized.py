"""Daily weight reference model, separate from the executable share ledger."""
import numpy as np
import pandas as pd


def backtest(prices, targets, cost_bps=5., borrow_bps=100.):
    if not prices.index.equals(targets.index) or not prices.columns.equals(targets.columns):
        raise ValueError('prices and targets must align exactly')
    if not np.isfinite(prices).all().all() or (prices <= 0).any().any():
        raise ValueError('positive complete prices required')
    if not np.isfinite(targets).all().all() or min(cost_bps, borrow_bps) < 0:
        raise ValueError('invalid targets or costs')
    returns = prices.pct_change(fill_method=None).fillna(0)
    # A signal observed at close t executes at close t+1, earns from t+2.
    held = targets.shift(2).fillna(0)
    gross = (held * returns).sum(axis=1)
    drift = held * (1 + returns).div(1 + gross, axis=0)
    executed = targets.shift(1).fillna(0)
    executed.iloc[-1] = 0  # charge final liquidation
    turnover = (executed - drift).abs().sum(axis=1)
    borrow = -held.clip(upper=0).sum(axis=1) * borrow_bps / 10000 / 252
    net = gross - turnover * cost_bps / 10000 - borrow
    if (net <= -1).any():
        raise ValueError('portfolio insolvent')
    return pd.DataFrame(dict(gross=gross, net=net, turnover=turnover,
                            borrow=borrow, equity=(1+net).cumprod()))


def diagnostics(ledger, factor, seed=1729, samples=500, block=20):
    r = ledger.net.to_numpy()
    if len(r) < block or not np.isfinite(factor).all():
        raise ValueError('insufficient or invalid evaluation observations')
    def sharpe(x):
        sd = np.std(x, ddof=1)
        return float(np.mean(x)/sd*np.sqrt(252)) if sd > 1e-12 else 0.
    rng = np.random.default_rng(seed)
    indices = (rng.integers(0,len(r),(samples,int(np.ceil(len(r)/block)),1)) + np.arange(block)) % len(r)
    estimates = [sharpe(r[i.ravel()[:len(r)]]) for i in indices]
    equity = np.r_[1., ledger.equity.to_numpy()]
    beta = np.linalg.lstsq(np.column_stack([np.ones(len(r)),factor]),r,rcond=None)[0][1]
    return dict(sharpe=sharpe(r), sharpe_ci_low=float(np.quantile(estimates,.025)),
                sharpe_ci_high=float(np.quantile(estimates,.975)), factor_beta=float(beta),
                maximum_drawdown=float(np.min(equity/np.maximum.accumulate(equity)-1)),
                turnover=float(ledger.turnover.sum()), net_return=float(equity[-1]-1))
