import numpy as np
import pandas as pd
from statarb.research.pca import targets
from statarb.evaluation.vectorized import backtest, diagnostics


def test_causality_and_limits():
    rng=np.random.default_rng(1)
    p=pd.DataFrame(np.exp(rng.normal(0,.01,(150,6)).cumsum(axis=0)))
    w=targets(p,window=60)
    changed=p.copy(); changed.iloc[100:]*=2
    pd.testing.assert_frame_equal(w.iloc[:100],targets(changed,window=60).iloc[:100])
    assert w.sum(axis=1).abs().max()<1e-10
    assert w.abs().max().max()<=.100000001
    assert w.abs().sum(axis=1).max()<=1.00000001


def test_execution_lag_and_costs():
    p=pd.DataFrame({'x':[100.,100.,110.,121.,121.]})
    w=pd.DataFrame({'x':[1.,1.,0.,0.,0.]})
    ledger=backtest(p,w,0,0)
    np.testing.assert_allclose(ledger.gross,[0,0,.1,.1,0])
    assert backtest(p,w,10,0).equity.iloc[-1]<ledger.equity.iloc[-1]


def test_bootstrap_reproducible():
    p=pd.DataFrame({'x':np.exp(np.random.default_rng(2).normal(0,.01,80).cumsum())})
    ledger=backtest(p,p*0+.5)
    factor=p.pct_change().fillna(0).x
    assert diagnostics(ledger,factor)==diagnostics(ledger,factor)


def test_yahoo_archive(monkeypatch,tmp_path):
    import sys
    import types
    from statarb.data.yahoo import download
    index=pd.bdate_range('2020-01-01',periods=310)
    class Ticker:
        def __init__(self,symbol): pass
        def history(self,**kwargs):
            assert kwargs['auto_adjust'] is False
            return pd.DataFrame({'Adj Close':np.arange(310)+100.},index=index)
    monkeypatch.setitem(sys.modules,'yfinance',types.SimpleNamespace(Ticker=Ticker))
    root=download(['A','B'],'2020-01-01','2022-01-01',tmp_path/'archive')
    assert pd.read_csv(root/'prices.csv').shape==(310,3)
    assert (root/'manifest.json').exists()
