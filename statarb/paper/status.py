"""Descriptive comparison for accumulated sessions; always display replay/forward mode."""
import json
import sqlite3
import numpy as np


def status(path,reference=None):
    with sqlite3.connect(path) as db:
        reg=json.loads(db.execute("SELECT payload FROM registry").fetchone()[0])
        rows=[json.loads(p) for p, in db.execute("SELECT payload FROM events WHERE type='ledger' ORDER BY session")]
        orders=db.execute("SELECT count(DISTINCT session) FROM events WHERE type='orders'").fetchone()[0]
    result=dict(mode=reg["mode"],elapsed_sessions=len(rows),start=reg["start"],config_hash=reg["config_hash"])
    if rows:
        equity=np.array([reg["lock"]["config"]["capital"]]+[r["equity"] for r in rows])
        result.update(last=rows[-1]["session"],drawdown=float(np.min(equity/np.maximum.accumulate(equity)-1)),
            turnover=sum(r["turnover"] for r in rows),signal_day_fraction=orders/len(rows),
            total_cost=sum(r["fees"]+r["slippage"]+r["borrow"] for r in rows))
    if reference and len(rows)>=20:
        import pandas as pd
        ledger=pd.read_csv(reference/"ledger.csv")
        orders_frame=pd.read_csv(reference/"orders.csv")
        hist=ledger[ledger.variant==reg["variant"]]
        e=np.r_[reg["lock"]["config"]["capital"],hist.equity]
        result["historical_comparison"]=dict(sessions=len(hist),drawdown=float(min(e/np.maximum.accumulate(e)-1)),
            turnover_per_session=hist.turnover.mean(),cost_per_session=hist[["fees","slippage","borrow"]].sum().sum()/len(hist),
            signal_day_fraction=orders_frame[orders_frame.variant==reg["variant"]].session.nunique()/len(hist) if len(orders_frame) else 0)
        result["turnover_per_session"]=result["turnover"]/len(rows)
        result["cost_per_session"]=result["total_cost"]/len(rows)
    return result
