import copy
import numpy as np
import pytest
from statarb.config import Config
from statarb.data.snapshot import Market,snapshot
from statarb.research.formation import formation
from statarb.simulation.engine import fold,admissible,Incomplete


@pytest.fixture(scope="module")
def sample(tmp_path_factory):
    root=tmp_path_factory.mktemp("risk")/"raw"
    snapshot(root,n=800)
    m=Market(root)
    models,_=formation(m,252)
    return m,models


def test_cap_boundaries():
    assert admissible(80,10,20,20,100)
    assert not admissible(80,10,21,0,100)
    assert not admissible(0,-29,10,-2,100)


def test_exit_never_uses_a_stale_open(sample):
    m,models=sample
    m=copy.deepcopy(m)
    cfg=Config()
    base=fold(m,252,315,models,cfg)
    exit_order=next(o for o in base["orders"] if not o["state"])
    i=m.ids.index(exit_order["instrument"])
    t=m.days.index(exit_order["session"])+1
    m.tradable_open[t:,i]=0
    with pytest.raises(Incomplete,match="unliquidated"):
        fold(m,252,315,models,cfg)


def test_unavailable_current_volume_cannot_move_open_fills(sample):
    m,models=sample
    cfg=Config()
    rows=fold(m,252,315,models,cfg)
    f=rows["fills"][0]
    t=m.days.index(f["session"])
    altered=copy.deepcopy(m)
    altered.volume[t]=0
    altered.adv[t]=0
    replay=fold(altered,252,315,models,cfg,through=t)
    assert [v for v in replay["fills"] if v["session"]==f["session"]]==[v for v in rows["fills"] if v["session"]==f["session"]]


def test_planted_break(sample):
    from statarb.evaluation.controls import break_control
    rows=break_control(sample[0])
    assert rows[1]["first_alarm_sessions"]==5
    assert rows[1]["mean_abs_fixed_z"]>rows[0]["mean_abs_fixed_z"]


@pytest.mark.parametrize("action_type", ["SPLIT", "DIVIDEND"])
def test_actions_through_the_execution_loop(sample, action_type):
    from types import SimpleNamespace

    market, models = sample
    config = Config(slippage_bps=0, commission_bps=0, borrow_annual=0)
    reference = fold(market, 252, 315, models, config)
    first_fill = reference["fills"][0]
    effective = market.days.index(first_fill["session"]) + 1
    instrument = first_fill["instrument"]
    column = market.ids.index(instrument)
    changed = copy.deepcopy(market)
    amount = 2 if action_type == "SPLIT" else 0.25
    changed.actions[market.days[effective]] = [SimpleNamespace(
        type=action_type, instrument_id=instrument, value=amount,
        payment=market.days[effective + 3],
    )]
    if action_type == "SPLIT":
        changed.open[effective:, column] /= amount
        changed.close[effective:, column] /= amount
    actual = fold(changed, 252, 315, models, config, through=effective)
    expected = reference["ledger"][effective - 252]
    last = actual["ledger"][-1]
    entitlement = 0
    if action_type == "DIVIDEND":
        units = sum(fill["quantity"] for fill in reference["fills"]
                    if fill["instrument"] == instrument
                    and fill["session"] < market.days[effective])
        entitlement = amount * units
        assert last["cash"] == pytest.approx(expected["cash"], abs=1e-8)
        assert last["receivable"] == pytest.approx(entitlement, abs=1e-8)
    assert last["equity"] == pytest.approx(expected["equity"] + entitlement, abs=1e-8)
