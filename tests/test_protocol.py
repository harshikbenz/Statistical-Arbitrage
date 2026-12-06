import json
import sqlite3
import numpy as np
import pytest
from statarb.config import Config
from statarb.data.snapshot import Market,snapshot
from statarb.evaluation.study import run
from statarb.paper.journal import register,step,correct
from statarb.simulation.engine import fold
from statarb.research.formation import formation


def test_reproduction_and_journal(tmp_path):
    path=tmp_path/"market"
    snapshot(path,n=756)
    cfg=Config(dataset=str(path),sessions=756)
    first=run(cfg,tmp_path/"first")
    second=run(cfg,tmp_path/"second")
    def load(path): return json.loads(path.read_text())
    assert load(first/"manifest.json")["canonical_hashes"]==load(second/"manifest.json")["canonical_hashes"]
    assert load(first/"metrics.json")==load(second/"metrics.json")
    for heading in ("Matched holdout","Benchmarks","Stress tests","Limitations","Uncertainty"):
        assert heading in (first/"report.html").read_text()
    m=Market(path)
    lock=load(first/"freeze.json")
    start=m.days.index(lock["first_holdout"])
    assert lock["last_development"]<lock["first_holdout"]
    journal=tmp_path/"replay.sqlite"
    register(journal,m,m.days[start],lock,"fixed","replay")
    models,_=formation(m,start)
    ref=fold(m,start,start+63,models,cfg,lock["parameters"])
    for t in range(start,start+20):
        assert step(journal,m,m.days[t])>0
        assert step(journal,m,m.days[t])==0
    with sqlite3.connect(journal) as con:
        rows=list(con.execute("SELECT payload FROM events WHERE type='ledger' ORDER BY session"))
        assert [json.loads(r[0])["equity"] for r in rows]==[r["equity"] for r in ref["ledger"][:20]]
    key=m.days[start]+"/daily"
    correct(journal,key,"provider note")
    correct(journal,key,"provider note")
    with sqlite3.connect(journal) as con:
        assert con.execute("SELECT count(*) FROM events WHERE type='revision'").fetchone()[0]==1


def test_missing_open_and_volume(panel_for_execution):
    m,models,cfg=panel_for_execution
    base=fold(m,252,315,models,cfg)
    entry=next(o for o in base["orders"] if o["state"])
    i=m.ids.index(entry["instrument"])
    t=m.days.index(entry["session"])+1
    m.open[t:t+2,i]=np.nan
    result=fold(m,252,315,models,cfg)
    assert not [f for f in result["fills"] if f["batch"]==entry["batch"]]
    assert any(e["event"]=="cancelled_entry" for e in result["events"])


@pytest.fixture
def panel_for_execution(tmp_path):
    root=tmp_path/"market"
    snapshot(root,n=800)
    m=Market(root)
    return m,formation(m,252)[0],Config()
