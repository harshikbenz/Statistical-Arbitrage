from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from statarb.data.snapshot import generate,validate,snapshot,Market
from statarb.simulation.accounting import Account


@pytest.mark.parametrize("mutation",["duplicate","high","volume","timezone"])
def test_invalid_rows(tmp_path,mutation):
    raw=tmp_path/"raw"
    generate(raw,30)
    p=raw/"bars.csv"
    bars=pd.read_csv(p)
    if mutation=="duplicate": bars=pd.concat([bars,bars.iloc[:1]])
    if mutation=="high": bars.loc[0,"high"]=.1
    if mutation=="volume": bars.loc[1,"volume"]=-1
    if mutation=="timezone": bars.loc[1,"open_available_at"]="2015-01-05 10:00"
    bars.to_csv(p,index=False)
    with pytest.raises(ValueError): validate(raw)


def test_snapshot_revision(tmp_path):
    src=tmp_path/"raw"
    generate(src,80)
    dest=tmp_path/"store"
    snapshot(dest,src)
    with pytest.raises(ValueError): snapshot(dest,src)
    with (dest/"bars.csv").open("a") as f: f.write("\n")
    with pytest.raises(ValueError,match="hash"): Market(dest)


def test_corporate_actions_and_weekend():
    a=Account(1000)
    a.fill("Y",10,10,0)
    a.fill("X",-5,20,0)
    a.split("Y",2)
    assert a.equity({"Y":5,"X":20})==1000
    assert a.dividend("Y",.2,"Monday")==4
    assert a.dividend("X",.5,"Monday")==-2.5
    assert a.cash==1000 and a.equity({"Y":5,"X":20})==1001.5
    assert a.settle("Monday")==1.5 and a.cash==1001.5
    assert a.borrow({"Y":5,"X":20},.03,3)==pytest.approx(.03*100*3/365)


def test_constant_price_roundtrip():
    rng=np.random.default_rng(3)
    for q in rng.uniform(.01,1000,25):
        a=Account(1000)
        a.fill("X",q,21,0)
        a.fill("X",-q,21,0)
        assert a.cash==pytest.approx(1000,abs=1e-10) and not a.shares
