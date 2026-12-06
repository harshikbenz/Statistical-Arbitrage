import numpy as np
import pytest
from statarb.strategy.signals import kalman,signal,streak
from statarb.data.snapshot import Market,snapshot
from statarb.config import Config
from statarb.research.formation import formation
from statarb.simulation.engine import fold
from statarb.paper.journal import pack


@pytest.fixture(scope="module")
def panel(tmp_path_factory):
    path=tmp_path_factory.mktemp("source")/"market"
    snapshot(path,n=800)
    return Market(path)


def test_pre_update_innovation():
    z,b,p,error,s=kalman(1,.01,0,1,0,10,12)
    assert (b,p,error,s,z)==pytest.approx((1.1,.005,2,2,2/np.sqrt(2)))


def test_monitor():
    n=0
    for i in range(5):
        n=streak(n,3.1)
        assert n==i+1
    assert streak(n,-4)==-1
    assert streak(n,np.nan)==0
    assert streak(n,3)==0


@pytest.mark.parametrize("state,z,age,target,reason",[
    (0,-2,0,0,"flat"),(0,-2.01,0,1,"entry"),(0,2.01,0,-1,"entry"),(0,4,0,0,"flat"),
    (1,-.5,4,0,"converged"),(-1,.5,6,0,"converged"),(-1,-4.1,20,0,"stop"),
    (1,-2.1,20,0,"timeout"),(1,-2,19,1,"hold"),(-1,2,19,-1,"hold")])
def test_boundaries(state,z,age,target,reason):
    assert signal(state,z,age,2,.5,20)==(target,reason)


def test_future_mutation(panel):
    import copy
    m=panel
    changed=copy.deepcopy(m)
    cutoff=282
    for column in ("open","close","volume"):
        getattr(changed,column)[cutoff+1:]*=1.37
    models,_=formation(m,252)
    alt,_=formation(changed,252)
    assert models and models==alt
    a=fold(m,252,315,models,Config(),variant="adaptive_monitor",through=cutoff)
    b=fold(changed,252,315,alt,Config(),variant="adaptive_monitor",through=cutoff)
    assert a["orders"] and pack(a)==pack(b)


def test_cash_only(panel):
    out=fold(panel,252,315,[],Config())
    assert not out["fills"]
    assert all(row["equity"]==100000 for row in out["ledger"])


def test_two_leg_batches(panel):
    import pandas as pd
    models,_=formation(panel,252)
    result=fold(panel,252,315,models,Config())
    orders=pd.DataFrame(result["orders"])
    fills=pd.DataFrame(result["fills"])
    assert fills.fill_id.is_unique
    joined=fills.merge(orders,on="order_id")
    assert (joined.time>=joined.eligible).all() and (joined.time>joined.decision).all()
    assert (joined.cutoff<=joined.decision).all()
    assert (fills.groupby(["batch","time"]).size()==2).all()
    assert (fills.groupby(["batch","time"]).scale.nunique()==1).all()
    assert result["ledger"][-1]["position_value"]==0
