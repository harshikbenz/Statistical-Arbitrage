# Statistical Arbitrage Lab

[![Research checks](https://github.com/harshikbenz/Statistical-Arbitrage/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/harshikbenz/Statistical-Arbitrage/actions/workflows/tests.yml)

**Problem statement.** When two related funds move unusually far apart, can a position in both funds profit from the gap closing after execution costs? Does updating the hedge or pausing after a persistent break improve the result? This project gives you a working simulator, an offline experiment, a trade ledger you can audit, and a guided first lesson.

**Start here if you're learning.** Open [the walkthrough](docs/learn.md), run the ten-session example below, then trace the first two records in [the order sample](evidence/orders_sample.csv) and [the fill sample](evidence/fills_sample.csv). [Measured results and release status](docs/results.md) explain what the evidence supports.

## Run locally

Use Python 3.12 and a terminal in the project folder. Initial dependency installation needs internet access. The study then runs offline. Make targets work on macOS and Linux.

```sh
make setup
make tiny
make test
make demo
```

The tiny example should finish with **$1,015** in cash. The demo prints a new directory under runs/. Open its report.html in your browser and keep the adjacent PNGs. To create the specific path used in the journal lesson, from a fresh checkout use:

```sh
source .venv/bin/activate
statarb generate --config configs/baseline.yaml
statarb validate --dataset data/synthetic
statarb run --config configs/baseline.yaml --out runs/baseline
```

If make demo has already created the snapshot, skip generate. Runs and snapshots are immutable. For a new run choose a new output name. If you already have the locked packages installed, the equivalent entry point is `python -m statarb.cli`. Use `python -m statarb.cli --help` for all commands. In VS Code choose the .venv Python interpreter and use Run and Debug → **1. Ten-session accounting example**. Tests are discoverable in the Testing panel.

## Folder map and reading order

| Location | Open first | What you learn |
| --- | --- | --- |
| docs/ | learn.md | A worked example, terminology and three exercises |
| fixtures/ | tiny_ledger.csv | Exact account balances in a ten-session market |
| statarb/simulation/ | accounting.py, then engine.py | Cash, positions, atomic pair fills, costs and corporate actions |
| statarb/data/ | snapshot.py | Seeded generation, public import, validation and input hashes |
| statarb/research/ | formation.py | Screening, regression, cointegration, adjusted p-values and half-life |
| statarb/strategy/ | signals.py | Entry/exit decisions, pre-update Kalman innovation and break alarm |
| statarb/evaluation/ | study.py, controls.py, report.py | Walk-forward selection, matched holdout, baselines, stress and report |
| statarb/paper/ | journal.py, status.py | Append-only daily replay, frozen decisions and corrections |
| configs/ | baseline.yaml | Capital, data location, fees, slippage, borrowing and liquidity limits |
| tests/ | test_tiny.py, then test_research.py | Accounting oracle, decision timing, future mutation and independent reruns |
| evidence/ | summary.md | Results from the committed methodology and selected outputs |
| data/, runs/ | generated locally | Full immutable datasets and research outputs |

## Study design

Five related pairs are planted among 20 synthetic instruments. Independent walks supply distractors. Pair formation uses 252 observed sessions, cointegration and a 5% Benjamini–Hochberg screen. The simulator trades only after the decision close. It applies separate one-way slippage, commission, borrow and portfolio limits. A grid of 12 settings is evaluated across non-overlapping 63-session development folds. The final 252 sessions compare four variants with frozen thresholds. Returns, cost sensitivities and bootstrap intervals are documented even when a scenario fails.

[Data card and licensed CSV import instructions](docs/data_card.md) · [Paper journal lesson](docs/paper.md) · [Build design](docs/design.md) · [Statistical test reference](https://www.statsmodels.org/stable/generated/statsmodels.tsa.stattools.coint.html)

## Reproduce with ETF data

The working demonstration ships synthetic prices generated from a seed. The real study requires a licensed raw ETF panel with corporate actions and an exchange calendar. The declared survivor-biased universe and import instructions are in the data card. Once you import it under data/etf-study, run `make reproduce`. No credentials, raw vendor data or brokerage connection are part of this repository.

## Classical research extension

Distance selection, separate ADF diagnostics, daily rolling OLS and OU estimates are implemented in a registered development experiment. Read [the lesson](docs/classical.md) and [the measured comparison](evidence/classical/comparison.csv). Run `statarb classical-study --config configs/baseline.yaml --out runs/classical-new`. The original final holdout is excluded.

## PCA and preliminary market study

See [the completion walkthrough](docs/completion.md) for the PCA strategy, delayed daily-weight reference, cost sensitivity, bootstrap intervals and Yahoo download commands.
