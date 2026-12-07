import numpy as np
import pytest
from statarb.research.classical import distance_score, rolling_score, estimate_ou, adf_diagnostic
from statarb.research.formation import formation
from statarb.data.snapshot import Market, snapshot
from statarb.config import Config
from statarb.evaluation.classical import run_classical


def test_distance_is_invariant_to_price_units():
    x = np.array([10.,11.,12.,11.])
    assert distance_score(x, 7*x) == pytest.approx(0)
    assert distance_score(x, x[::-1]) > 0


def test_ou_recovers_known_process():
    rng = np.random.default_rng(14)
    series = np.zeros(20000)
    for t in range(1,len(series)):
        series[t] = .2+.9*series[t-1]+rng.normal(0,.3)
    model = estimate_ou(series)
    assert model.equilibrium == pytest.approx(2,abs=.1)
    assert model.speed == pytest.approx(-np.log(.9),abs=.02)
    assert model.half_life == pytest.approx(np.log(2)/model.speed)
    assert adf_diagnostic(series)["p_value"] < .01
    with pytest.raises(ValueError):
        estimate_ou(np.ones(30))


def test_rolling_fit_excludes_scored_observation():
    x = np.arange(100.,163.)
    y = 12+1.5*x+np.sin(x)
    z, beta = rolling_score(x,y,163,270)
    changed_z, changed_beta = rolling_score(x,y,163,300)
    assert beta == changed_beta
    assert changed_z > z
    assert beta == pytest.approx(1.5,abs=.01)


def test_classical_entrypoint_and_causality(tmp_path):
    import copy
    from statarb.simulation.engine import fold
    from statarb.paper.journal import pack
    source = tmp_path/"source"
    snapshot(source,n=756)
    market = Market(source)
    models, audit = formation(market,252,method="distance")
    assert models and any(row["reason"]=="selected" for row in audit)
    changed = copy.deepcopy(market)
    changed.close[281:] *= 1.5
    changed.open[281:] *= 1.5
    config = Config(dataset=str(source),sessions=756)
    a = fold(market,252,315,models,config,variant="rolling",through=280)
    b = fold(changed,252,315,models,config,variant="rolling",through=280)
    assert pack(a)==pack(b)
    path = run_classical(config,tmp_path/"study")
    import pandas as pd
    assert len(pd.read_csv(path/"comparison.csv")) == 4
    assert pd.read_csv(path/"ledger.csv").session.max() < market.days[-252]
