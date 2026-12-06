"""Declare the search before inspecting the holdout. Keep every validation trial."""
from dataclasses import asdict
from itertools import product
from pathlib import Path
import hashlib
import json
import os
import platform
import resource
import subprocess
import sys
import tempfile
import time
from datetime import datetime,timezone
from importlib import metadata,util
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_info,threadpool_limits
from ..data.snapshot import Market,digest
from ..research.formation import formation
from ..simulation.engine import fold,Incomplete


GRID=list(product((1.5,2.,2.5),(0.,.5),(10,20)))
VARIANTS=("fixed","fixed_monitor","adaptive","adaptive_monitor")


def dump(path,data):
    path.write_text(json.dumps(data,indent=2,sort_keys=True,allow_nan=False,default=str))


def summary(rows,capital):
    ledger=pd.DataFrame(rows["ledger"])
    r=ledger.daily_return.to_numpy()
    equity=np.r_[capital,ledger.equity]
    sd=np.std(r,ddof=1)
    years=max(1,(pd.Timestamp(ledger.session.iloc[-1])-pd.Timestamp(ledger.session.iloc[0])).days)/365.2425
    pnl=[t["pnl"] for t in rows["trades"]]
    return dict(net_return=float(equity[-1]/capital-1),gross_pnl=float(equity[-1]-capital+ledger[["fees","slippage","borrow"]].sum().sum()),
        cagr=float((equity[-1]/capital)**(1/years)-1),vol=float(sd*np.sqrt(252)),
        sharpe=float(np.mean(r)*np.sqrt(252)/sd) if sd>1e-15 else None,
        drawdown=float((equity/np.maximum.accumulate(equity)-1).min()),turnover=float(ledger.turnover.sum()),
        time_invested=float((ledger.gross>0).mean()),trades=len(pnl),leg_fills=len(rows["fills"]),
        mean_holding=float(np.mean([t["holding"] for t in rows["trades"]])) if pnl else None,
        hit_rate=float(np.mean(np.array(pnl)>0)) if pnl else None,average_trade=float(np.mean(pnl)) if pnl else None,
        fees=float(ledger.fees.sum()),borrow=float(ledger.borrow.sum()),slippage=float(ledger.slippage.sum()),
        rejections=sum("reject" in e["event"] or "cancel" in e["event"] for e in rows["events"]))


def interval(r,length,seed):
    rng=np.random.default_rng(seed)
    blocks=rng.integers(0,len(r)-length+1,(1000,int(np.ceil(len(r)/length))))
    samples=r[(blocks[:,:,None]+np.arange(length)).reshape(1000,-1)[:,:len(r)]]
    return np.quantile(samples.mean(axis=1)*252,[.025,.975]).tolist()


def path_run(m,folds,cfg,params,variant):
    combined={}
    cash=cfg.capital
    carry={}
    for start,end,models in folds:
        rows=fold(m,start,end,models,cfg,params,variant,cash,carry=carry)
        carry=json.loads(rows["ledger"][-1]["settlement_schedule"])
        for row in rows["ledger"]: row["realized_pnl"]+=cash-cfg.capital
        # A dividend payable after the fold remains an economic entitlement.
        # Flat fold boundaries roll total wealth into the next account.
        cash=rows["ledger"][-1]["equity"]
        for k,v in rows.items(): combined.setdefault(k,[]).extend(v)
    return combined


def save_table(folder,name,rows):
    empty_columns={"events":["variant","session","pair","event","batch"],"orders":["variant","order_id","batch","session","model","cutoff","decision","eligible","instrument","quantity","state","reason"],
        "fills":["variant","fill_id","order_id","batch","session","pair","instrument","time","quantity","raw_open","price","fee","scale"],
        "trades":["variant","session","pair","holding","pnl"],"controls":["control","sessions","breach_episodes","first_alarm_sessions"],
        "models":["model","start","x_id","y_id"],"signals":["variant","session","model","state","target","z"],
        "attribution":["variant","session","pair","condition","net_pnl"],"formation":["x","y","cutoff","reason"]}
    frame=pd.DataFrame(rows) if rows else pd.DataFrame(columns=empty_columns.get(name,[]))
    frame.to_csv(folder/f"{name}.csv",index=False)
    if util.find_spec("pyarrow"): frame.to_parquet(folder/f"{name}.parquet",index=False)
    return digest(frame.to_csv(index=False,float_format="%.12g").encode())


def buy_hold(m,start,capital,cfg):
    from ..simulation.accounting import Account
    account=Account(capital)
    marks=m.close[start-1].copy()
    ids=np.where(m.eligible[start-1] & np.isfinite(marks))[0]
    for t in range(start,len(m.days)):
        day=m.days[t]
        for a in m.actions.get(day,[]):
            i=m.ids.index(a.instrument_id)
            if a.type=="SPLIT":
                account.split(i,a.value)
                marks[i]/=a.value
            else: account.dividend(i,a.value,day if pd.isna(a.payment) else a.payment)
        account.settle(day)
        if t==start:
            for i in ids:
                op=m.open[t,i]
                if not np.isfinite(op) or not m.adv[t-1,i]>0: continue
                price=op*(1+cfg.slippage_bps/10000)
                q=min(capital/len(ids)/(price*(1+cfg.commission_bps/10000)),m.adv[t-1,i]*cfg.adv_fraction)
                account.fill(i,q,price,q*price*cfg.commission_bps/10000)
        marks=np.where(np.isfinite(m.close[t]),m.close[t],marks)
    return account.equity(marks)/capital-1


def execute_study(m,cfg,out):
    boundary=len(m.days)-252
    if boundary<504: raise ValueError("need at least 756 sessions")
    dev_starts=range(boundary-63*((boundary-252)//63),boundary,63)
    audits,models,experiments,stress=[],[],[],[]
    def prepare(starts,forced=False):
        folds=[]
        for start in starts:
            chosen,log=formation(m,start,forced)
            if not forced:
                audits.extend(log)
                models.extend(dict(**asdict(x),model=x.key,start=m.days[start],x_id=m.ids[x.x],y_id=m.ids[x.y]) for x in chosen)
            folds.append((start,start+63,chosen))
        return folds
    dev=prepare(dev_starts)
    scores=[]
    for p in GRID:
        r=[]
        for start,end,chosen in dev:
            result=fold(m,start,end,chosen,cfg,p)
            stat=summary(result,cfg.capital)
            experiments.append(dict(entry=p[0],exit=p[1],hold=p[2],fold=m.days[start],**stat))
            r.extend(row["daily_return"] for row in result["ledger"])
        score=np.mean(r)/np.std(r,ddof=1) if np.std(r)>1e-15 else -float("inf")
        scores.append(score)
    selected=GRID[int(np.argmax(scores))]
    for row in experiments: row["selected"]=(row["entry"],row["exit"],row["hold"])==selected
    lock=dict(parameters=selected,variants=VARIANTS,first_holdout=m.days[boundary],last_development=m.days[boundary-1],
              config=cfg.model_dump(),rule="maximum pooled development Sharpe; first grid entry breaks ties")
    dump(out/"freeze.json",lock)
    hold=prepare(range(boundary,len(m.days),63))
    tables={}
    comparison={}
    returns={}
    boot=[]
    for variant in VARIANTS:
        result=path_run(m,hold,cfg,selected,variant)
        stat=summary(result,cfg.capital)
        rets=np.array([v["daily_return"] for v in result["ledger"]])
        br=pd.Series(m.close[boundary-1:,m.benchmark]).pct_change(fill_method=None).iloc[1:].to_numpy()
        finite=np.isfinite(br)
        stat["market_beta"]=float(np.cov(rets[finite],br[finite])[0,1]/br[finite].var(ddof=1)) if sum(finite)>1 and br[finite].var()>0 else None
        comparison[variant]=stat
        returns[variant]=rets
        contributions=pd.DataFrame(result["attribution"])
        by_day=contributions.groupby("session").net_pnl.sum() if len(contributions) else {}
        for t,row in enumerate(result["ledger"]):
            previous=result["ledger"][t-1]["equity"] if t else cfg.capital
            if abs(row["equity"]-previous-by_day.get(row["session"],0))>.01:
                raise AssertionError("daily attribution failed")
        for k,v in result.items(): tables.setdefault(k,[]).extend(dict(variant=variant,**row) for row in v)
        for length in (5,10,20):
            boot.append(dict(variant=variant,block=length,annual_mean_ci=interval(rets,length,cfg.seed+1),
                paired_vs_fixed_ci=interval(rets-returns["fixed"],length,cfg.seed+1)))
    cases=[(f"slippage_{s}",dict(slippage_bps=s)) for s in (0,5,10,20)]
    cases += [(f"borrow_{b}",dict(borrow_annual=b)) for b in (0,.03,.1)]
    cases += [("delay_2",dict(delay=2)),("adverse",dict(slippage_bps=20,borrow_annual=.1,delay=2))]
    cases += [(f"capital_{c}",dict(capital=c)) for c in (100000,1e6,1e7)]
    for name,changes in cases:
        config=cfg.model_copy(update=changes)
        try:
            result=path_run(m,hold,config,selected,"fixed")
            entry_ids={o["batch"] for o in result["orders"] if o["state"]}
            scales={f["batch"]:f["scale"] for f in result["fills"] if f["batch"] in entry_ids}
            stress.append(dict(case=name,capital=config.capital,status="ok",entry_orders=len(entry_ids),
                scaled_entries=sum(s<.999999 for s in scales.values()),unfilled=len(entry_ids)-len(scales),
                share_fill_fraction=sum(scales.values())/len(entry_ids) if entry_ids else None,**summary(result,config.capital)))
        except Incomplete as exc: stress.append(dict(case=name,status=str(exc),capital=config.capital))
    forced=path_run(m,prepare(range(boundary,len(m.days),63),True),cfg,selected,"fixed")
    baselines=dict(cash=0.,equal_weight_mark_to_market=buy_hold(m,boundary,cfg.capital,cfg),
                   predeclared_pair=summary(forced,cfg.capital)["net_return"])
    from .controls import break_control
    tables["controls"]=break_control(m)
    tables["universe"]=[dict(session=d,instrument=m.ids[i],eligible=bool(flag),reason="listed" if flag else "outside_listing")
                        for t,d in enumerate(m.days) for i,flag in enumerate(m.eligible[t])]
    tables.update(formation=audits,models=models,experiments=experiments,stress=stress)
    hashes={k:save_table(out,k,v) for k,v in tables.items()}
    dump(out/"metrics.json",dict(variants=comparison,baselines=baselines,bootstrap=boot))
    return hashes


def run(cfg,out):
    from .report import render
    out=Path(out)
    if out.exists(): raise ValueError(f"output already exists: {out}")
    out.parent.mkdir(parents=True,exist_ok=True)
    start=time.monotonic()
    utc=datetime.now(timezone.utc).isoformat()
    m=Market(cfg.dataset)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp,threadpool_limits(limits=1):
        stage=Path(tmp)/"result"
        stage.mkdir()
        try:
            hashes=execute_study(m,cfg,stage)
            def git(*args):
                r=subprocess.run(["git",*args],capture_output=True,text=True)
                return r.stdout.strip() if r.returncode==0 else None
            sources={p.relative_to(Path(__file__).parents[2]).as_posix():digest(p.read_bytes())
                     for p in Path(__file__).parents[1].rglob("*.py")}
            identity=dict(config=cfg.model_dump(),inputs=m.manifest["files"],sources=sources)
            manifest=dict(run_id=digest(json.dumps(identity,sort_keys=True).encode())[:16],**identity,
                canonical_hashes=hashes,freeze_hash=digest((stage/"freeze.json").read_bytes()),source=m.meta,
                revision=git("rev-parse","HEAD"),dirty=bool(git("status","--porcelain")),started=utc,
                python=sys.version,platform=platform.platform(),cpu=platform.machine(),blas=threadpool_info(),
                argv=sys.argv,versions={k:metadata.version(k) for k in ("numpy","pandas","statsmodels","scipy","matplotlib","pydantic")},
                arrow=metadata.version("pyarrow") if util.find_spec("pyarrow") else None,
                sessions=len(m.days),instruments=len(m.ids),elapsed_seconds=time.monotonic()-start)
            dump(stage/"manifest.json",manifest)
            render(stage)
            manifest.update(finished=datetime.now(timezone.utc).isoformat(),elapsed_seconds=time.monotonic()-start,
                peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if sys.platform=="darwin" else 1024),
                outputs={p.name:digest(p.read_bytes()) for p in stage.iterdir() if p.name!="manifest.json"})
            dump(stage/"manifest.json",manifest)
            stage.rename(out)
        except Exception as exc:
            dump(out.with_suffix(".failed.json"),dict(error=str(exc),type=type(exc).__name__))
            raise
    return out
