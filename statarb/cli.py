import argparse
import json
import sqlite3
import sys
from pathlib import Path
import pandas as pd
from .config import read
from .data.snapshot import Market,snapshot
from .evaluation.study import run,VARIANTS
from .evaluation.report import render
from .paper.journal import register,step,correct
from .simulation.engine import Incomplete
from .tiny import run as tiny


def main():
    parser=argparse.ArgumentParser(description="Daily statistical-arbitrage research lab")
    sub=parser.add_subparsers(dest="cmd",required=True)
    def command(name,*options):
        p=sub.add_parser(name)
        for key in options:
            default={"config":"configs/baseline.yaml","dataset":"data/synthetic","journal":"paper.sqlite",
                     "variant":"fixed","mode":"replay"}.get(key)
            p.add_argument("--"+key,default=default,required=default is None,
                choices=VARIANTS if key=="variant" else ("replay","forward") if key=="mode" else None)
        return p
    command("yahoo-download","symbols","start","end","out")
    command("tiny")
    command("generate","config")
    command("validate","dataset")
    command("import-csv","source","dataset")
    command("run","config","out")
    command("evaluate","run")
    command("classical-study","config","out")
    command("paper-init","dataset","freeze","session","journal","mode","variant")
    command("paper-step","dataset","session","journal").add_argument("--receipt")
    command("paper-correct","journal","key","note")
    command("paper-status","journal").add_argument("--reference",type=Path)
    a=parser.parse_args()
    try:
        if a.cmd=="yahoo-download":
            from .data.yahoo import download
            print(download(a.symbols.split(","),a.start,a.end,a.out))
        elif a.cmd=="tiny":
            orders,fills,ledger=tiny()
            print("Orders",orders,"\nFills",fills,"\n",pd.DataFrame(ledger,columns=["session","cash","equity"]).to_string(index=False))
        elif a.cmd=="generate":
            cfg=read(a.config)
            snapshot(cfg.dataset,n=cfg.sessions,seed=cfg.seed)
        elif a.cmd=="import-csv": snapshot(a.dataset,a.source)
        elif a.cmd=="validate":
            m=Market(a.dataset)
            print(json.dumps(m.manifest,indent=2))
        elif a.cmd=="run": print(run(read(a.config),Path(a.out)))
        elif a.cmd=="classical-study":
            from .evaluation.classical import run_classical
            print(run_classical(read(a.config), a.out))
        elif a.cmd=="evaluate": render(Path(a.run))
        elif a.cmd=="paper-init": register(a.journal,Market(a.dataset),a.session,json.loads(Path(a.freeze).read_text()),a.variant,a.mode)
        elif a.cmd=="paper-step": print("events appended",step(a.journal,Market(a.dataset),a.session,a.receipt))
        elif a.cmd=="paper-correct": correct(a.journal,a.key,a.note)
        elif a.cmd=="paper-status":
            from .paper.status import status
            print(json.dumps(status(a.journal,a.reference),indent=2))
    except Incomplete as exc:
        print(str(exc),file=sys.stderr)
        return 3
    except AssertionError as exc:
        print(str(exc),file=sys.stderr)
        return 4
    except (ValueError,OSError,KeyError,sqlite3.Error,IndexError) as exc:
        print(str(exc),file=sys.stderr)
        return 2
    return 0


if __name__=="__main__": sys.exit(main())
