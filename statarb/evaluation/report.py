"""Render only persisted evidence; offline HTML and PNG figures."""
import json
from html import escape
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def render(root):
    def read(name):
        try: return pd.read_csv(root/f"{name}.csv")
        except pd.errors.EmptyDataError: return pd.DataFrame()
    def table(frame):
        return frame.to_html(index=False,border=0,float_format=lambda v:f"{v:,.4f}")
    def chart(name,draw):
        fig,ax=plt.subplots(figsize=(9,3.4),layout="constrained")
        draw(ax)
        ax.grid(alpha=.2)
        fig.savefig(root/f"{name}.png",dpi=120)
        plt.close(fig)
        return f'<img src="{name}.png" alt="{name.replace("_"," ")}">'
    l,e,s,a=map(read,("ledger","experiments","stress","attribution"))
    data=json.loads((root/"metrics.json").read_text())
    man=json.loads((root/"manifest.json").read_text())
    lock=json.loads((root/"freeze.json").read_text())
    f=l[l.variant=="fixed"].set_index("session")
    f.index=pd.to_datetime(f.index)
    equity=f.equity
    cap=man["config"]["capital"]
    cost=f[["fees","slippage","borrow"]].sum(axis=1).cumsum()
    figures=[chart("equity",lambda ax:pd.DataFrame({"Net USD":equity,"Gross on same fills":equity+cost}).plot(ax=ax)),
             chart("drawdown_exposure",lambda ax:pd.DataFrame({"Drawdown %":100*(equity/equity.cummax().clip(lower=cap)-1),
                     "Gross exposure %":100*f.gross/equity,"Net exposure %":100*f.net/equity}).plot(ax=ax)),
             chart("parameter_stability",lambda ax:e.pivot_table(index="fold",columns=["entry","exit","hold"],values="net_return").plot(ax=ax,legend=False,ylabel="Fold return",rot=25)),
             chart("capacity",lambda ax:s[s.case.str.startswith("capital_")].plot(x="capital",y="share_fill_fraction",logx=True,ax=ax,marker="o",ylim=(0,1.05)))]
    controls=read("controls")
    diagnostics=read("formation")
    groups=""
    if not a.empty:
        a["year"]=a.session.str[:4]
        c=a[a.variant=="fixed"].groupby(["pair","year"]).net_pnl.sum().unstack(fill_value=0)
        figures.append(chart("contribution",lambda ax:c.plot.bar(ax=ax,rot=20,ylabel="Net P&L (USD)")))
        contributions=a.groupby(["variant","pair","year","condition"],as_index=False)[["net_pnl","gross_pnl","fees","slippage","borrow","gross_exposure"]].sum()
        contributions.to_csv(root/"contributions.csv",index=False)
        top=c.sum(axis=1).idxmax()
        groups=f"<p>Largest fixed-model contribution: {escape(top)}, USD {c.loc[top].sum():,.2f}. Subtracting it leaves USD {c.sum().sum()-c.loc[top].sum():,.2f}.</p>"
    variants=pd.DataFrame(data["variants"]).T.rename_axis("variant").reset_index()
    fixed=data["variants"]["fixed"]
    adapted=data["variants"]["adaptive_monitor"]
    text=f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Pairs research report</title>
<style>body{{max-width:1100px;margin:40px auto;padding:0 20px;font:16px/1.55 system-ui;color:#173337}}h1,h2{{line-height:1.15}}img{{width:100%;max-width:900px}}table{{border-collapse:collapse;font-size:13px}}td,th{{padding:5px 9px;border-bottom:1px solid #ccd}}article{{overflow-x:auto}}code{{background:#edf2f1}}</style>
<h1>Does an adaptive hedge improve pairs trading?</h1><p>Run <code>{man['run_id']}</code> · {escape(man['source']['source'])} · {man['instruments']} instruments · {man['sessions']} sessions.</p>
<p>The final 252 sessions begin {lock['first_holdout']}. Development selected entry, exit and maximum holding {lock['parameters']}. The grid and 63-session folds are in experiments.csv. Every pair diagnostic and rejection is in formation.csv.</p>
<h2>Matched holdout</h2><p>The fixed strategy returned {fixed['net_return']:.2%} after costs. The adaptive hedge with the break monitor returned {adapted['net_return']:.2%}. Adaptive sizing changes both innovation scaling and the entry hedge. The simulation uses fractional shares, zero cash interest and zero short rebate.</p><article>{table(variants)}</article>
<h2>Benchmarks</h2>{table(pd.DataFrame(data['baselines'].items(),columns=['baseline','holdout return']))}
<p>Buy and hold enters at the first open and ends marked to market. The fixed predeclared pair uses the same two-leg simulator.</p>
<h2>Portfolio and contributors</h2>{''.join(figures)}{groups}
<h2>Formation diagnostics</h2>{table(diagnostics.reason.value_counts().rename_axis("outcome").reset_index(name="candidates"))}<h2>Planted break control</h2>{table(controls)}<h2>Stress tests and unsuccessful scenarios</h2><article>{table(s)}</article>
<h2>Uncertainty</h2><p>95% moving-block intervals for annualized mean daily return and its paired difference versus fixed. Each uses 1,000 draws conditional on this path. They do not correct for strategy selection.</p>{table(pd.DataFrame(data['bootstrap']))}
<h2>Limitations</h2><p>Atomic opening fills, assumed borrow and volume participation simplify execution. Generated relationships make synthetic results engineering evidence. A current-listing ETF universe is survivor-biased. Undefined statistics are blank when volatility or trade count is zero. No prospective observations are included.</p>
<p>Full evidence: ledger.csv, signals.csv, orders.csv, fills.csv, trades.csv, attribution.csv, experiments.csv, models.csv and manifest.json.</p></html>"""
    (root/"report.html").write_text(text)
