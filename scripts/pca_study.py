"""Run from repository root: python scripts/pca_study.py --help."""
import hashlib
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from statarb.research.pca import targets
from statarb.evaluation.vectorized import backtest, diagnostics

p=argparse.ArgumentParser()
p.add_argument('--prices',help='complete adjusted-price CSV with date index; omit for synthetic')
p.add_argument('--out',required=True)
a=p.parse_args()
out=Path(a.out)
if out.exists():
    raise ValueError('immutable destination exists')
out.mkdir(parents=True)
if a.prices:
    prices=pd.read_csv(a.prices,index_col=0,parse_dates=True)
    source='preliminary supplied adjusted prices'
else:
    rng=np.random.default_rng(1729)
    common=rng.normal(0,.006,(1000,1))
    residual=np.zeros((1000,10))
    for t in range(1,1000):
        residual[t]=.9*residual[t-1]+rng.normal(0,.005,10)
    prices=pd.DataFrame(100*np.exp(np.cumsum(common,axis=0)+residual),index=pd.bdate_range('2015-01-01',periods=1000))
    source='synthetic illustration, not market performance'
if len(prices)<600 or not prices.index.is_monotonic_increasing or prices.index.has_duplicates:
    raise ValueError('need at least 600 ordered unique observations')
registration=dict(source=source,window=252,lookbacks=[10,20,40],components=[1,2],cost_bps=[0,5,10,20],holdout=252,seed=1729)
(out/'registration.json').write_text(json.dumps(registration,indent=2))
prices.to_csv(out/'prices.csv')
rows=[]
for components in registration['components']:
    for lookback in registration['lookbacks']:
        w=targets(prices,components=components,lookback=lookback)
        for cost in registration['cost_bps']:
            ledger=backtest(prices,w,cost_bps=cost)
            # All specifications reported. No selection using the final period.
            for period,section in [('development',slice(254,-252)),('holdout',slice(-252,None))]:
                part=ledger.iloc[section].copy()
                part['equity']=(1+part.net).cumprod()
                factor=prices.pct_change().mean(axis=1).iloc[section]
                rows.append(dict(components=components,lookback=lookback,cost_bps=cost,period=period,**diagnostics(part,factor)))
            if components==2 and lookback==20 and cost==5:
                ledger.to_csv(out/'ledger.csv'); w.to_csv(out/'weights.csv')
results=pd.DataFrame(rows); results.to_csv(out/'comparison.csv',index=False)
# Plotly loaded by the browser from a pinned CDN version; CSV remains usable offline.
series=json.dumps(dict(x=ledger.index.astype(str).tolist(),y=ledger.equity.tolist(),type='scatter',name='Last registered sensitivity specification'))
(out/'report.html').write_text('<html><meta charset="utf-8"><script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script><h1>PCA residual research</h1><p>'+source+'</p><p>Daily close execution with one-session delay. Proportional cost approximation, fixed borrow rate, no liquidity or locate simulation. Factor beta uses equal-weight universe return. Confidence intervals use circular 20-day block bootstrap; they do not correct for model selection.</p><div id="chart"></div><script>Plotly.newPlot("chart",['+series+']);</script>'+results.to_html(index=False)+'</html>')
print(out)

(out/"manifest.json").write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()},indent=2))
