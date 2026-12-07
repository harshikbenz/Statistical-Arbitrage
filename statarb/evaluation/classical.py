"""A separately registered development experiment; original holdout stays excluded."""
from dataclasses import asdict
from pathlib import Path
import json
import tempfile
import numpy as np
import pandas as pd
from ..data.snapshot import Market, digest
from ..research.formation import formation
from ..research.classical import adf_diagnostic, estimate_ou
from .study import path_run, summary, save_table, dump


def run_classical(config, destination):
    market = Market(config.dataset)
    destination = Path(destination)
    if destination.exists():
        raise ValueError("immutable experiment destination already exists")
    destination.parent.mkdir(parents=True, exist_ok=True)
    boundary = len(market.days) - 252
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        stage = Path(temporary) / "experiment"
        stage.mkdir()
        registration = dict(config=config.model_dump(), parameters=[2,.5,20],
                            rolling_window=63, excluded_holdout=market.days[boundary],
                            methods=["cointegration","distance"], hedges=["fixed","rolling"],
                            source_hashes={str(p):digest(p.read_bytes()) for p in Path("statarb").rglob("*.py")},
                            input_hashes=market.manifest["files"])
        dump(stage/"registration.json", registration)
        results, diagnostics, audit, outputs = [], [], [], {}
        for method in registration["methods"]:
            folds = []
            for start in range(252, boundary-62, 63):
                models, candidates = formation(market, start, method=method)
                audit.extend(dict(method=method, **row) for row in candidates)
                folds.append((start,start+63,models))
                for model in models:
                    prices = market.close[start-252:start,[model.x,model.y]].copy()
                    # Use the same cutoff share basis as formation.
                    for offset, day in enumerate(market.days[start-252:start]):
                        for action in market.actions.get(day, []):
                            if action.type == "SPLIT" and action.instrument_id in (market.ids[model.x],market.ids[model.y]):
                                col = 0 if action.instrument_id == market.ids[model.x] else 1
                                prices[:offset,col] /= action.value
                    residual = prices[:,1]-model.a-model.b*prices[:,0]
                    row = dict(method=method,cutoff=model.cutoff,model=model.key)
                    for name, values in (("x",prices[:,0]),("y",prices[:,1]),
                                         ("dx",np.diff(prices[:,0])),("dy",np.diff(prices[:,1])),
                                         ("spread",residual)):
                        row.update({name+"_"+key:value for key,value in adf_diagnostic(values).items()})
                    try:
                        row.update(asdict(estimate_ou(residual)))
                        row["ou_reason"] = "ok"
                    except ValueError as error:
                        row["ou_reason"] = str(error)
                    diagnostics.append(row)
            for hedge in registration["hedges"]:
                data = path_run(market, folds, config, (2,.5,20), hedge)
                name = method+"_"+hedge
                results.append(dict(variant=name,**summary(data,config.capital)))
                for table, rows in data.items():
                    outputs.setdefault(table,[]).extend(dict(variant=name,**row) for row in rows)
        outputs.update(comparison=results,diagnostics=diagnostics,formation=audit)
        hashes = {name:save_table(stage,name,rows) for name,rows in outputs.items()}
        dump(stage/"manifest.json",dict(canonical_hashes=hashes,registration_hash=digest((stage/"registration.json").read_bytes())))
        table = pd.DataFrame(results).to_html(index=False)
        (stage/"report.html").write_text(
            "<html><meta charset='utf-8'><title>Classical development experiment</title>"
            "<h1>Distance selection and rolling hedges</h1>"
            "<p>Development results only. Thresholds were predeclared. Original final holdout excluded.</p>"
            +table+"<p>See diagnostics.csv for ADF and OU estimates. Residual ADF p-values are descriptive. "
            "Engle–Granger supplies the cointegration screening test. Distance ranking retains the same hedge "
            "and half-life safety filters. All variants use the existing cost and account engine.</p></html>")
        stage.rename(destination)
    return destination
