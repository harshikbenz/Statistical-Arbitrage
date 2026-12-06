"""Write a small review bundle from a completed, local research run."""
import json
import shutil
import sys
from pathlib import Path
import pandas as pd
from statarb.tiny import run


def collect(root):
    dest=Path("evidence")
    dest.mkdir(exist_ok=True)
    for name in ("metrics.json","manifest.json","freeze.json","stress.csv","controls.csv","contributions.csv",
                 "equity.png","drawdown_exposure.png","parameter_stability.png","capacity.png","contribution.png","report.html"):
        if (root/name).exists(): shutil.copy2(root/name,dest/name)
    for key in ("orders","fills","ledger","signals"):
        frame=pd.read_csv(root/f"{key}.csv")
        frame[frame.variant=="fixed"].head(16).to_csv(dest/f"{key}_sample.csv",index=False)
    for name,columns,rows in zip(("orders","fills","ledger"),(("day","symbol","quantity"),("day","symbol","quantity","price"),("day","cash","equity")),run()):
        pd.DataFrame(rows,columns=columns).to_csv(f"fixtures/tiny_{name}.csv",index=False)
    man=json.loads((root/"manifest.json").read_text())
    stats=json.loads((root/"metrics.json").read_text())
    selected=json.loads((root/"freeze.json").read_text())
    text=["# Measured synthetic study",f"Run `{man['run_id']}` used {man['instruments']} instruments and {man['sessions']} practice sessions. The final 252 sessions began {selected['first_holdout']}. The selected entry, exit and maximum holding were {selected['parameters']}.",
          "| Variant | Net return | Worst drawdown | Completed trades |","|---|---:|---:|---:|"]
    for name,v in stats["variants"].items():
        text.append(f"| {name} | {v['net_return']:.2%} | {v['drawdown']:.2%} | {v['trades']} |")
    text+=["",f"The full study and reporting pass took {man['elapsed_seconds']:.2f} seconds. Peak process RSS was {man['peak_rss_mb']:.1f} MiB. The manifest records the machine, numerical libraries and input hashes.",
           "","![Synthetic gross and net equity](equity.png)","","The practice market contains planted relationships. These figures are simulation results. Read stress.csv for incomplete capital runs and metrics.json for conditional uncertainty intervals."]
    (dest/"summary.md").write_text("\n".join(text)+"\n")


if __name__=="__main__": collect(Path(sys.argv[1]))
