"""Immutable, hash-checked raw CSV bundles; no forward fill."""
import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd


def digest(data):
    return hashlib.sha256(data).hexdigest()


def generate(directory, n=1500, seed=1729):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2015-01-05", periods=n)
    datestr = dates.strftime("%Y-%m-%d")
    op = (dates + pd.Timedelta(hours=9, minutes=30)).tz_localize("America/New_York").tz_convert("UTC")
    cl = (dates + pd.Timedelta(hours=16)).tz_localize("America/New_York").tz_convert("UTC")
    bars, instruments = [], []
    for pair in range(10):
        x = 120 + pair + rng.normal(0, .75, n).cumsum()
        s = np.zeros(n)
        for t in range(1, n):
            noise = .45 * (2 if pair == 1 and t >= n//2 else 1)
            s[t] = .87*s[t-1] + rng.normal(0, noise)
        slope = .85 + .03*pair
        y = 15 + slope*x + s
        if pair == 0:
            y[n//2:] += .25 * x[n//2:]
        if pair >= 5:
            y = 100 + rng.normal(0, .8, n).cumsum()
        for leg, close in (("X", x), ("Y", y)):
            symbol = f"P{pair:02d}{leg}"
            opening = np.r_[close[0], close[:-1]] + rng.normal(0,.18,n)
            bars.append(pd.DataFrame(dict(instrument_id=symbol,session=datestr,open=opening,
                high=np.maximum(close,opening)+.1,low=np.minimum(close,opening)-.1,
                close=close,volume=rng.integers(20000,150000,n),source="synthetic-v1",
                open_available_at=op,close_available_at=cl)))
            instruments.append((symbol,symbol,f"group{pair//2}","USD","practice",.01,1,datestr[0],datestr[-1]))
    directory.mkdir(parents=True)
    pd.concat(bars).sort_values(["session","instrument_id"]).to_csv(directory/"bars.csv",index=False)
    pd.DataFrame(instruments,columns="instrument_id symbol group currency calendar tick_size lot_size listing delisting".split()).to_csv(directory/"instruments.csv",index=False)
    pd.DataFrame(dict(session=datestr,open_available_at=op,close_available_at=cl)).to_csv(directory/"calendar.csv",index=False)
    pd.DataFrame(columns="id instrument_id session known_at type value payment".split()).to_csv(directory/"actions.csv",index=False)
    (directory/"source.json").write_text(json.dumps(dict(source="synthetic-v1",license="redistributable generated fixture",basis="raw",seed=seed,benchmark="P00X",actions_complete=True)))


def validate(root):
    meta = json.loads((root/"source.json").read_text())
    if meta["basis"] != "raw" or meta["actions_complete"] is not True or not meta["license"] or not meta["source"]:
        raise ValueError("source.json requires raw basis, complete action coverage, source and terms")
    b, i, c, a = [pd.read_csv(root/f"{s}.csv") for s in ("bars","instruments","calendar","actions")]
    def require(condition, message):
        if not condition:
            raise ValueError(message)
    require(not i.instrument_id.duplicated().any() and set(b.instrument_id)<=set(i.instrument_id), "invalid instrument IDs")
    require(set(i.currency)=={"USD"} and meta["benchmark"] in set(i.instrument_id), "currency/benchmark")
    require(not c.session.duplicated().any() and c.session.is_monotonic_increasing, "calendar ordering")
    for col in ("open_available_at","close_available_at"):
        for frame in (b,c):
            utc_ok=frame[col].str.contains(r"(?:Z|[+]00:00)$",regex=True,na=False)
            require(utc_ok.all(), f"UTC required in {col} rows {list(frame.index[~utc_ok][:8])}")
            frame[col]=pd.to_datetime(frame[col],utc=True)
        ref=b.session.map(c.set_index("session")[col])
        bad=b[col]!=ref
        require(not bad.any(), f"calendar mismatch {col} rows {list(b.index[bad][:8])}")
    require((c.close_available_at>c.open_available_at).all() and (c.open_available_at.iloc[1:].to_numpy()>c.close_available_at.iloc[:-1].to_numpy()).all(),"invalid session times")
    vals=b[["open","high","low","close"]]
    bad=(b.duplicated(["instrument_id","session"],keep=False) | ((vals<=0)|np.isinf(vals)).any(axis=1)
         | (b.low>b[["open","close"]].min(axis=1)) | (b.high<b[["open","close"]].max(axis=1))
         | (b.low>b.high) | b.volume.isna() | (b.volume<0) | (b.volume%1!=0))
    require(not bad.any(), f"invalid bars at row IDs {list(b.index[bad][:20])}")
    require(not a.id.duplicated().any(), "duplicate action IDs")
    for row in a.itertuples():
        require(row.instrument_id in set(i.instrument_id) and row.session in set(c.session), f"unknown action {row.id}")
        stamp=pd.Timestamp(row.known_at)
        require(stamp.tzinfo is not None and stamp<=c.set_index("session").at[row.session,"open_available_at"],f"late action {row.id}")
        require(row.type in ("SPLIT","DIVIDEND") and np.isfinite(row.value) and row.value>0,f"action type/value {row.id}")
        require(pd.isna(row.payment) or str(row.payment)>=row.session,f"payment precedes entitlement {row.id}")
    if "tradable_open" in b:
        require(b.tradable_open.isin([True,False,0,1]).all(),"invalid tradable_open; expected true/false")
    else:
        b["tradable_open"]=True
    require(i.listing.notna().all() and not (i.listing>i.delisting.fillna("9999-12-31")).any(),"listing interval")
    return b,i,c,a,meta


def snapshot(destination, source=None, n=1500, seed=1729):
    dest=Path(destination)
    if dest.exists():
        raise ValueError(f"immutable destination already exists: {dest}")
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        raw=Path(tmp)/"snapshot"
        if source:
            raw.mkdir()
            for name in ("bars.csv","instruments.csv","actions.csv","calendar.csv","source.json"):
                shutil.copyfile(Path(source)/name,raw/name)
        else:
            generate(raw,n,seed)
        b,i,c,a,meta=validate(raw)
        files={f.name:digest(f.read_bytes()) for f in sorted(raw.iterdir())}
        manifest=dict(version=1,files=files,source=meta,rows=[len(x) for x in (b,i,c,a)],
                      first=c.session.iloc[0],last=c.session.iloc[-1],retrieved=datetime.now(timezone.utc).isoformat())
        (raw/"manifest.json").write_text(json.dumps(manifest,indent=2))
        raw.rename(dest)


class Market:
    def __init__(self, root):
        root=Path(root)
        self.manifest=json.loads((root/"manifest.json").read_text())
        for name,h in self.manifest["files"].items():
            if digest((root/name).read_bytes())!=h:
                raise ValueError(f"snapshot hash mismatch: {name}")
        bars,inst,cal,actions,self.meta=validate(root)
        self.ids=sorted(inst.instrument_id)
        self.groups=inst.set_index("instrument_id").group.to_dict()
        self.days=list(cal.session)
        self.open_time=cal.open_available_at.astype(str).tolist()
        self.close_time=cal.close_available_at.astype(str).tolist()
        self.dates=pd.DatetimeIndex(cal.session)
        idx=inst.set_index("instrument_id")
        self.eligible=np.array([[(idx.at[s,"listing"]<=d and (pd.isna(idx.at[s,"delisting"]) or d<=idx.at[s,"delisting"])) for s in self.ids] for d in self.days])
        for key in ("open","close","volume","tradable_open"):
            panel=bars.pivot(index="session",columns="instrument_id",values=key).reindex(index=self.days,columns=self.ids)
            setattr(self,key,panel.to_numpy(float))
        self.adv=pd.DataFrame(self.volume).rolling(20).mean().to_numpy()
        self.actions={d:list(g.sort_values("type",ascending=False).itertuples()) for d,g in actions.groupby("session")}
        # Translate historic volume to today's share basis inside each ADV window.
        for d,events in self.actions.items():
            effective=self.days.index(d)
            for action in events:
                if action.type!="SPLIT": continue
                col=self.ids.index(action.instrument_id)
                for t in range(max(effective,19),min(effective+19,len(self.days))):
                    window=self.volume[t-19:t+1,col].copy()
                    for day in self.days[t-19:t+1]:
                        for event in self.actions.get(day,[]):
                            if event.type=="SPLIT" and event.instrument_id==action.instrument_id:
                                window[:self.days.index(day)-(t-19)]*=event.value
                    self.adv[t,col]=window.mean()
        self.benchmark=self.ids.index(self.meta["benchmark"])
