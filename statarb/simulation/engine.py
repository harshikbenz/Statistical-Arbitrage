"""One fold in timestamp order. Orders are atomic and share quantities stay frozen."""
from dataclasses import dataclass, field
import json
import math
import numpy as np
import pandas as pd
from .accounting import Account
from ..strategy.signals import kalman, signal, streak


class Incomplete(RuntimeError):
    pass


@dataclass
class Book:
    model: object
    account: Account = field(default_factory=lambda: Account(0))
    state: int = 0
    entered: int = 0
    pending: dict | None = None
    alarm: int = 0
    paused: bool = False
    last_value: float = 0
    cycle_start: float = 0

    def __post_init__(self):
        self.beta=self.model.b
        self.p=self.model.p0
        self.key=self.model.key


def exposure(books,marks):
    values=[q*marks[i] for book in books for i,q in book.account.shares.items()]
    return sum(map(abs,values)),sum(values)


def admissible(gross,net,addition,delta,equity):
    return gross+addition<=equity+1e-8 and abs(net+delta)<=.3*equity+1e-8


def fold(m,start,end,models,cfg,params=(2,.5,20),variant="fixed",capital=None,through=None,carry=None):
    initial=cfg.capital if capital is None else capital
    carried=dict(carry or {})
    books=[Book(model) for model in models]
    marks=m.close[start-1].copy()
    stale=np.zeros(len(m.ids),int)
    equity=initial
    rows={k:[] for k in ("ledger","orders","fills","events","signals","attribution","trades")}
    benchmark=pd.Series(m.close[start-252:end,m.benchmark]).pct_change(fill_method=None).rolling(20).std()
    vol_cutoff=benchmark.iloc[:252].median()
    for t in range(start,min(end,through+1) if through is not None else end):
        day=m.days[t]
        old_payment=sum(carried.pop(d) for d in list(carried) if d<=day)
        prev=equity
        op=m.open[t]
        open_marks=np.where(np.isfinite(op),op,marks)
        days=(m.dates[t]-m.dates[t-1]).days
        charges={}
        for book in books:
            a=book.account
            fee=a.borrow(marks,cfg.borrow_annual,days)
            charges[book.key]=dict(fees=0.,slippage=0.,borrow=fee,dividend_cash=0.,notional=0.)
            for action in m.actions.get(day,[]):
                i=m.ids.index(action.instrument_id)
                if i not in (book.model.x,book.model.y): continue
                if action.type=="SPLIT":
                    a.split(i,action.value)
                    book.paused=True
                    if book.pending and book.pending["state"]:
                        rows["events"].append(dict(session=day,pair=book.key,event="split_cancel_entry"))
                        book.pending=None
                    if book.pending:
                        book.pending["adv"][i]*=action.value
                else:
                    payment=day if pd.isna(action.payment) else next((d for d in m.days[t:] if d>=action.payment),action.payment)
                    a.dividend(i,action.value,payment)
            charges[book.key]["dividend_cash"]=a.settle(day)
        for action in m.actions.get(day,[]):
            if action.type=="SPLIT":
                i=m.ids.index(action.instrument_id)
                marks[i]/=action.value
                if not np.isfinite(op[i]): open_marks[i]=marks[i]
        # Prioritize exits; use the actual remaining portfolio for subsequent entries.
        for book in sorted(books,key=lambda item:bool(item.pending and item.pending["state"])):
            order=book.pending
            if not order or order["due"]>t: continue
            entry=bool(order["state"])
            a=book.account
            legs=order["legs"] if entry else {i:-q for i,q in a.shares.items()}
            available=all(np.isfinite(op[i]) and m.tradable_open[t,i]==1 and order["adv"][i]>0 for i in legs)
            if not available:
                order["misses"]+=1
                event="deferred_entry" if entry else "stale_exit"
                if entry and order["misses"]>=2:
                    event="cancelled_entry"
                    book.pending=None
                rows["events"].append(dict(session=day,pair=book.key,batch=order["id"],event=event))
                continue
            scale=min([1.]+[cfg.adv_fraction*order["adv"][i]/abs(q) for i,q in legs.items()])
            if entry:
                wealth=initial+sum(b.account.equity(open_marks) for b in books)
                gross,net=exposure(books,open_marks)
                delta=sum(q*op[i] for i,q in legs.items())
                added=sum(abs(q*op[i]) for i,q in legs.items())
                # Deduct entry friction from available post-fill equity before checking caps.
                friction=added*(cfg.slippage_bps+cfg.commission_bps*(1+cfg.slippage_bps/10000))/10000
                scale=min(scale,(wealth-gross)/(added+friction),.2*wealth/(added+.2*friction))
                for sign in (-1,1):
                    denominator=sign*delta+.3*friction
                    if denominator>0: scale=min(scale,(.3*wealth-sign*net)/denominator)
                if scale<=1e-10 or not all(m.eligible[t,i] for i in legs):
                    rows["events"].append(dict(session=day,pair=book.key,batch=order["id"],event="rejected_at_open"))
                    book.pending=None
                    continue
                book.cycle_start=book.last_value
            for i,q in legs.items():
                dq=q*scale
                price=op[i]*(1+math.copysign(cfg.slippage_bps/10000,dq))
                fee=abs(dq*price)*cfg.commission_bps/10000
                a.fill(i,dq,price,fee)
                ch=charges[book.key]
                ch["fees"]+=fee
                ch["slippage"]+=dq*(price-op[i])
                ch["notional"]+=abs(dq*price)
                oid=f"{order['id']}-{i}"
                rows["fills"].append(dict(fill_id=f"{oid}-{t}",order_id=oid,batch=order["id"],session=day,
                    pair=book.key,instrument=m.ids[i],time=m.open_time[t],quantity=dq,raw_open=op[i],
                    price=price,fee=fee,scale=scale))
            if entry:
                book.entered=t
                book.state=order["state"]
            elif not a.shares:
                book.state=0
                rows["trades"].append(dict(session=day,pair=book.key,holding=t-book.entered,
                    pnl=a.equity(open_marks)-book.cycle_start))
            if entry or not a.shares: book.pending=None
        valid=np.isfinite(m.close[t])
        marks=np.where(valid,m.close[t],marks)
        stale=np.where(valid,0,stale+1)
        equity=initial+sum(b.account.equity(marks) for b in books)
        if equity<=0: raise Incomplete(f"insolvency on {day}")
        gross,net=exposure(books,marks)
        pending_gross,pending_net=gross,net
        for b in books:
            if b.pending and b.pending["state"]:
                for i,q in b.pending["legs"].items():
                    pending_gross+=abs(q*marks[i])
                    pending_net+=q*marks[i]
        blocked=any(stale[i]>=2 for b in books for i in b.account.shares)
        condition="high" if benchmark.iloc[t-start+251]>vol_cutoff else "ordinary"
        for b in books:
            model=b.model
            x,y=model.x,model.y
            value=b.account.equity(marks)
            pnl=value-b.last_value
            b.last_value=value
            ch=charges[b.key]
            rows["attribution"].append(dict(session=day,pair=f"{m.ids[y]}/{m.ids[x]}",model=b.key,
                condition=condition,net_pnl=pnl,gross_pnl=pnl+ch["fees"]+ch["borrow"]+ch["slippage"],
                gross_exposure=exposure([b],marks)[0],**ch))
            observed=valid[x] and valid[y]
            z=np.nan
            prior=b.beta
            error=variance=np.nan
            if observed:
                fixed=(marks[y]-model.a-model.b*marks[x]-model.mu)/np.sqrt(model.variance)
                b.alarm=streak(b.alarm,fixed)
                if "monitor" in variant and abs(b.alarm)>=5 and not b.paused:
                    b.paused=True
                    rows["events"].append(dict(session=day,pair=b.key,event="break_pause"))
                z=fixed
                if "adaptive" in variant:
                    z,b.beta,b.p,error,variance=kalman(b.beta,b.p,model.q,model.variance,model.a,marks[x],marks[y])
            else: b.alarm=0
            rolling_invalid = False
            if observed and "rolling" in variant:
                from ..research.classical import rolling_score
                history = m.close[t-63:t, [x,y]].copy()
                for offset, history_day in enumerate(m.days[t-63:t]):
                    for action in m.actions.get(history_day, []):
                        if action.type == "SPLIT" and action.instrument_id in (m.ids[x], m.ids[y]):
                            column = 0 if action.instrument_id == m.ids[x] else 1
                            history[:offset,column] /= action.value
                try:
                    z, b.beta = rolling_score(history[:,0], history[:,1], marks[x], marks[y])
                except ValueError:
                    rolling_invalid = True
            invalid=rolling_invalid or not .1<=b.beta<=10 or not np.isfinite(b.p)
            target,reason=signal(b.state,z,t-b.entered+1,*params,paused=b.paused or invalid)
            if b.paused and observed and not b.state and params[0]<abs(z)<4:
                rows["events"].append(dict(session=day,pair=b.key,event="skipped_paused_entry"))
            if t>=end-1-cfg.delay: target,reason=0,"fold_liquidation"
            if not (m.eligible[t,x] and m.eligible[t,y]): target,reason=0,"ineligible"
            rows["signals"].append(dict(session=day,observed_at=m.close_time[t],model=b.key,cutoff=model.cutoff,
                x=marks[x] if valid[x] else None,y=marks[y] if valid[y] else None,z=z,prior=prior,
                innovation=error,variance=variance,posterior=b.beta,p=b.p,state=b.state,target=target,streak=b.alarm,paused=b.paused,reason=reason))
            if b.pending and b.pending["state"] and (b.paused or invalid or t>=end-1-cfg.delay or blocked):
                b.pending=None
            if b.pending or target==b.state or t+cfg.delay>=end: continue
            if target:
                if blocked or not observed: continue
                k=.2*equity/(marks[y]+b.beta*marks[x])
                legs={y:target*k,x:-target*b.beta*k}
                delta=sum(q*marks[i] for i,q in legs.items())
                if not admissible(pending_gross,pending_net,.2*equity,delta,equity):
                    rows["events"].append(dict(session=day,pair=b.key,event="rejected_close_cap"))
                    continue
                pending_gross+=.2*equity
                pending_net+=delta
            else: legs={i:-q for i,q in b.account.shares.items()}
            batch=f"{t}-{x}-{y}"
            b.pending=dict(id=batch,due=t+cfg.delay,legs=legs,state=target,
                           adv={i:m.adv[t,i] for i in legs},misses=0)
            for i,q in legs.items():
                rows["orders"].append(dict(order_id=f"{batch}-{i}",batch=batch,session=day,model=b.key,
                    cutoff=model.cutoff,decision=m.close_time[t],eligible=m.open_time[t+cfg.delay],
                    instrument=m.ids[i],quantity=q,state=target,reason=reason))
        totals={k:sum(ch[k] for ch in charges.values()) for k in ("fees","slippage","borrow","dividend_cash","notional")}
        totals["dividend_cash"]+=old_payment
        schedule=dict(carried)
        for b in books:
            for date,amt in b.account.receivables.items():
                schedule[date]=schedule.get(date,0)+amt
        unrealized=sum(b.account.unrealized(marks) for b in books)
        cash=initial+sum(b.account.cash for b in books)-sum(carried.values())
        receivable=sum(schedule.values())
        rows["ledger"].append(dict(session=day,equity=equity,cash=cash,position_value=net,receivable=receivable,
            unrealized_pnl=unrealized,realized_pnl=equity-initial-unrealized,settlement_schedule=json.dumps(schedule,sort_keys=True),
            long_exposure=(gross+net)/2,short_exposure=(gross-net)/2,gross=gross,net=net,stale=sum(stale[i]>0 for b in books for i in b.account.shares),
            daily_return=equity/prev-1,turnover=totals["notional"]/prev,**totals))
        assert abs(cash+net+receivable-equity)<.00001
    if (through is None or through>=end-1) and any(b.account.shares for b in books):
        raise Incomplete(f"unliquidated positions at {m.days[end-1]}")
    return rows
