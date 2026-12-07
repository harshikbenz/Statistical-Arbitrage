"""Optional preliminary adjusted-price research input, never a raw Market bundle."""
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd


def download(symbols, start, end, destination):
    import yfinance as yf
    root=Path(destination)
    if root.exists():
        raise ValueError('destination already exists')
    symbols=sorted(set(symbols))
    frames={}
    for symbol in symbols:
        frame=yf.Ticker(symbol).history(start=start,end=end,auto_adjust=False,actions=True,raise_errors=True)
        if frame.empty or 'Adj Close' not in frame:
            raise ValueError('missing adjusted history for '+symbol)
        frames[symbol]=frame
    prices=pd.concat({s:f['Adj Close'] for s,f in frames.items()},axis=1)
    before=len(prices)
    prices=prices.sort_index().dropna()
    if prices.index.has_duplicates or len(prices)<300 or not np.isfinite(prices).all().all() or (prices<=0).any().any():
        raise ValueError('invalid or insufficient aligned history')
    root.mkdir(parents=True)
    for symbol,frame in frames.items():
        # Enumerated names avoid treating user symbols as filesystem paths.
        frame.to_csv(root/f'source_{symbols.index(symbol)}.csv')
    prices.to_csv(root/'prices.csv')
    (root/'manifest.json').write_text(json.dumps(dict(symbols=symbols,start=start,end=end,
        basis='Yahoo adjusted close, preliminary total-return approximation',dropped_sessions=before-len(prices),
        limitations='Current selected universe has survivorship bias. No point-in-time constituents, borrow availability, delisted coverage or historical revision guarantees. Personal research; verify provider terms.',
        files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in root.glob('*.csv')}),indent=2))
    return root
