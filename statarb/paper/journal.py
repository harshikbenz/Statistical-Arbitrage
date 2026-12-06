"""An explicitly invoked, append-only daily replay or forward observation journal."""
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
from ..config import Config
from ..research.formation import formation
from ..simulation.engine import fold


def clean(x):
    if isinstance(x,dict): return {k:clean(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)): return [clean(v) for v in x]
    if isinstance(x,np.generic): return clean(x.item())
    if isinstance(x,float) and not np.isfinite(x): return None
    return x


def pack(x):
    return json.dumps(clean(x),sort_keys=True,separators=(",",":"),allow_nan=False)


def fingerprint(m,start,end):
    h=hashlib.sha256()
    h.update(pack([m.ids,m.groups,m.meta["benchmark"]]).encode())
    for t in range(start,end):
        h.update(pack([m.days[t],m.open_time[t],m.close_time[t],m.open[t].tolist(),
              m.close[t].tolist(),m.volume[t].tolist(),m.tradable_open[t].tolist(),m.eligible[t].tolist(),
              [str(a) for a in m.actions.get(m.days[t],[])]]).encode())
    return h.hexdigest()


def connection(path):
    con=sqlite3.connect(path,timeout=10)
    con.execute("CREATE TABLE IF NOT EXISTS registry (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS events (key TEXT PRIMARY KEY, session TEXT, type TEXT, payload TEXT, receipt TEXT)")
    return con


def register(path,m,start,lock,variant,mode):
    idx=m.days.index(start)
    if idx<252: raise ValueError("252 formation sessions required")
    if mode=="forward" and pd.Timestamp.now(tz="UTC")>=pd.Timestamp(m.open_time[idx]):
        raise ValueError("register forward mode before the first session opens")
    data=dict(start=start,variant=variant,mode=mode,registered=datetime.now(timezone.utc).isoformat(),
        lock=lock,history=fingerprint(m,idx-252,idx),config_hash=hashlib.sha256(pack(lock).encode()).hexdigest(),
        code_hash=hashlib.sha256(b"".join(p.read_bytes() for p in sorted(Path(__file__).parents[1].rglob("*.py")))).hexdigest())
    with connection(path) as con: con.execute("INSERT INTO registry VALUES(1,?)",(pack(data),))


def step(path,m,session,receipt=None):
    with connection(path) as con:
        con.execute("BEGIN IMMEDIATE")
        reg=json.loads(con.execute("SELECT payload FROM registry WHERE id=1").fetchone()[0])
        start=m.days.index(reg["start"])
        t=m.days.index(session)
        if t<start: raise ValueError("session before journal start")
        current_code=hashlib.sha256(b"".join(p.read_bytes() for p in sorted(Path(__file__).parents[1].rglob("*.py")))).hexdigest()
        if current_code!=reg["code_hash"]: raise ValueError("registered code version changed")
        if fingerprint(m,start-252,start)!=reg["history"]: raise ValueError("formation history revised")
        received=pd.Timestamp(receipt or datetime.now(timezone.utc))
        if received.tzinfo is None: raise ValueError("receipt requires timezone")
        if reg["mode"]=="forward" and not pd.Timestamp(m.close_time[t])<=received<=pd.Timestamp.now(tz="UTC"):
            raise ValueError("forward input receipt must follow the close and precede now")
        prior=list(con.execute("SELECT session,payload FROM events WHERE type='daily' ORDER BY session"))
        fp=fingerprint(m,t,t+1)
        for day,payload in prior:
            j=m.days.index(day)
            if json.loads(payload)["input_hash"]!=fingerprint(m,j,j+1):
                raise ValueError("revised data; append a correction and continue using the original decision inputs")
        if any(day==session for day,_ in prior): return 0
        if t!=start+len(prior): raise ValueError("append sessions in order")
        f=start+63*((t-start)//63)
        capital=reg["lock"]["config"]["capital"]
        carry={}
        if f>start:
            last=json.loads(prior[f-start-1][1])
            capital=last["equity"]
            carry=last["carry"]
        cfg=Config(**reg["lock"]["config"])
        models,_=formation(m,f)
        # Only the end index is needed for liquidation scheduling. The current snapshot
        # must carry planned calendar sessions ahead of today's observed prices.
        if t+cfg.delay>=len(m.days): raise ValueError("extend the supplied calendar beyond the decision")
        rows=fold(m,f,f+63,models,cfg,reg["lock"]["parameters"],reg["variant"],capital,through=t,carry=carry)
        for row in rows["ledger"]: row["realized_pnl"]+=capital-cfg.capital
        count=0
        for kind in ("signals","orders","fills","events","ledger"):
            for n,row in enumerate(v for v in rows[kind] if v["session"]==session):
                key=f"{session}/{kind}/{n}"
                con.execute("INSERT INTO events VALUES(?,?,?,?,?)",(key,session,kind,pack(row),str(received)))
                count+=1
        payload=dict(input_hash=fp,equity=rows["ledger"][-1]["equity"],mode=reg["mode"],carry=json.loads(rows["ledger"][-1]["settlement_schedule"]))
        con.execute("INSERT INTO events VALUES(?,?,?,?,?)",(session+"/daily",session,"daily",pack(payload),str(received)))
        return count+1


def correct(path,key,note):
    with connection(path) as con:
        result=con.execute("SELECT session FROM events WHERE key=?",(key,)).fetchone()
        if not result: raise ValueError("unknown original event")
        rev=hashlib.sha256((key+note).encode()).hexdigest()
        con.execute("INSERT OR IGNORE INTO events VALUES(?,?,?,?,?)",(rev,result[0],"revision",
            pack(dict(original=key,note=note)),datetime.now(timezone.utc).isoformat()))
