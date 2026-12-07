"""Causal PCA residual momentum reversal with dollar and factor constraints."""
import numpy as np
import pandas as pd


def targets(prices, window=252, components=2, lookback=20, gross_limit=1., position_limit=.1):
    if window <= lookback or not 0 < components < prices.shape[1]-1:
        raise ValueError('invalid PCA dimensions')
    if not np.isfinite(prices).all().all() or (prices <= 0).any().any():
        raise ValueError('PCA requires positive complete prices')
    if min(gross_limit,position_limit) <= 0:
        raise ValueError('limits must be positive')
    returns = prices.pct_change(fill_method=None)
    weights = pd.DataFrame(0.,index=prices.index,columns=prices.columns)
    for t in range(window,len(prices)):
        train = returns.iloc[t-window+1:t+1].to_numpy()
        mean = train.mean(axis=0)
        centered = train-mean
        _,_,vt = np.linalg.svd(centered,full_matrices=False)
        loadings = vt[:components].T
        residual = centered - centered@loadings@loadings.T
        scale = residual.std(axis=0,ddof=1)*np.sqrt(lookback)
        signal = -residual[-lookback:].sum(axis=0)/np.maximum(scale,1e-10)
        constraints = np.column_stack([np.ones(prices.shape[1]),loadings])
        w = signal-constraints@np.linalg.lstsq(constraints,signal,rcond=None)[0]
        w *= min(gross_limit/max(np.abs(w).sum(),1e-12),position_limit/max(np.abs(w).max(),1e-12))
        weights.iloc[t] = w
    return weights
