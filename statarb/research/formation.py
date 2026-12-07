"""Research only sees the trailing arrays handed to fit()."""
from dataclasses import asdict, dataclass
from itertools import combinations
import hashlib
import json
import numpy as np
from statsmodels.tsa.stattools import coint
from statsmodels.stats.multitest import multipletests


@dataclass(frozen=True)
class Model:
    x: int
    y: int
    cutoff: str
    a: float
    b: float
    mu: float
    variance: float
    p0: float
    q: float
    half_life: float
    raw_p: float
    adj_p: float

    @property
    def key(self):
        return hashlib.sha256(json.dumps(asdict(self),sort_keys=True).encode()).hexdigest()[:20]


def fit(prices, volume, ids, groups, eligible, cutoff, forced=False, method="cointegration"):
    from .classical import distance_score
    if method not in ("cointegration", "distance"):
        raise ValueError("unknown selection method")
    ranked, audit, tested = [], [], []
    for x,y in combinations(range(len(ids)),2):
        if groups[ids[x]]!=groups[ids[y]] or (forced and (x,y)!=(0,1)):
            continue
        row=dict(x=ids[x],y=ids[y],cutoff=cutoff,reason="ineligible")
        audit.append(row)
        xy=prices[:,[x,y]]
        if not (eligible[[x,y]].all() and np.isfinite(xy).all() and (volume[-20:,[x,y]].mean(axis=0)>0).all()):
            continue
        ret=np.diff(xy,axis=0)/xy[:-1]
        if (ret.std(axis=0)<1e-12).any():
            row["reason"]="constant_returns"
            continue
        corr=abs(np.corrcoef(ret.T)[0,1])
        row.update(correlation=corr,reason="screen_limit")
        distance = distance_score(xy[:,0], xy[:,1])
        row["distance"] = distance
        ranked.append((distance if method == "distance" else -corr,x,y,row))
    for _,x,y,row in sorted(ranked)[:100]:
        X,Y=prices[:,x],prices[:,y]
        b,a=np.polyfit(X,Y,1)
        s=Y-a-b*X
        if s.std()<1e-9:
            row["reason"]="degenerate_spread"
            continue
        p=float(coint(Y,X,trend="c",maxlag=3,autolag="aic")[1])
        phi=np.polyfit(s[:-1],s[1:],1)[0]
        half=-np.log(2)/np.log(phi) if 0<phi<1 else np.nan
        r=s.var(ddof=1)
        row.update(raw_p=p,half_life=half,beta=b,n=len(s),lag="AIC<=3")
        tested.append((row,(x,y,cutoff,a,b,s.mean(),r,r/np.sum((X-X.mean())**2),1e-4*r/np.mean(X**2),half,p)))
    qs=multipletests([v[-1] for _,v in tested],method="fdr_bh")[1] if tested else []
    models,used=[],set()
    for q,(row,v) in sorted(zip(qs,tested),key=lambda t:(t[1][0]["distance"] if method == "distance" else t[0],t[1][1][:2])):
        m=Model(*v,float(q))
        row["adj_p"]=q
        if method == "cointegration" and q>.05 and not forced: reason="bh_screen"
        elif not .1<=m.b<=10: reason="hedge_bounds"
        elif not 2<=m.half_life<=60 and not forced: reason="half_life"
        elif used.intersection((m.x,m.y)) or len(models)>=5: reason="overlap_or_limit"
        else:
            reason="selected"
            models.append(m)
            used.update((m.x,m.y))
        row["reason"]=reason
    return models,audit


def formation(market,start,forced=False, method="cointegration"):
    hist=market.close[start-252:start].copy()
    for j,d in enumerate(market.days[start-252:start]):
        for action in market.actions.get(d,[]):
            if action.type=="SPLIT":
                hist[:j,market.ids.index(action.instrument_id)]/=action.value
    return fit(hist,market.volume[start-252:start],market.ids,market.groups,
               market.eligible[start-1],market.close_time[start-1],forced,method)
