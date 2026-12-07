# Completing the research workflow

The question is whether residual deviations predict subsequent returns after trading costs. The new PCA experiment complements the executable pairs study. They have different execution assumptions and must not be ranked as if they shared an execution model.

## Run in the VS Code terminal

From the project folder:

```sh
.venv/bin/python -m pytest -q
.venv/bin/python scripts/pca_study.py --out runs/my-pca
.venv/bin/python -m pip install -e '.[yahoo]'
.venv/bin/python -m statarb.cli yahoo-download --symbols SPY,QQQ,IWM,DIA,EFA,EEM,TLT,IEF,GLD,SLV --start 2015-01-01 --end 2026-01-01 --out data/yahoo-prototype
.venv/bin/python scripts/pca_study.py --prices data/yahoo-prototype/prices.csv --out runs/my-market-pca
```

Open report.html in the output folder. The interactive chart needs internet for the pinned Plotly JavaScript file. CSV results work offline. Output directories are immutable: choose a fresh name for each run.

## Understand the files

- `statarb/research/pca.py`: fits principal components on a trailing window. Components represent common return movements. Residuals are what remains after projecting those movements out. The signal reverses accumulated residual returns. Projection removes dollar exposure and fitted component exposures; uniform scaling preserves these constraints while enforcing gross and per-asset caps. Statistical neutrality is not guaranteed neutrality to every real market factor.
- `statarb/evaluation/vectorized.py`: a close signal waits until the next close for execution and starts earning afterward. Turnover includes drifted holdings and final liquidation. Linear costs combine fees and slippage. Borrow is a fixed annual rate on short exposure. This weight approximation does not model locates, discrete shares, cash interest or liquidity. Use the original event simulator for those supported execution details.
- `scripts/pca_study.py`: registers 24 combinations before evaluation, reports development and final 252-session results separately. No best holdout configuration is selected. It writes weights, ledger, comparison and HTML. Revisiting this final period makes it research history rather than a fresh untouched test.
- `statarb/data/yahoo.py`: archives provider responses, aligns complete adjusted closes without filling gaps, and saves hashes and limitations. It deliberately does not invent historical availability timestamps or treat Yahoo as a validated raw corporate-action bundle.

Sharpe scales average daily return by daily volatility. Maximum drawdown measures loss from a preceding equity peak, including initial capital. The confidence interval resamples 20-day blocks to preserve some serial dependence; it omits selection uncertainty. Factor beta is a regression on the equal-weight universe return, not a full Fama–French attribution. Trade-level statistics remain available in the original pairs ledger; the PCA reference reports turnover rather than misleadingly calling each rebalance a completed trade.

## Exercises

1. Follow the execution-lag test by hand. Explain why today's signal cannot earn today's return.
2. Compare the 0 and 20 basis-point rows. Explain why high turnover consumes gross gains.
3. Compare a 10-day and 40-day residual lookback without selecting a winner on the holdout.
4. Check that each weights row sums to approximately zero and no absolute weight exceeds 0.1.
5. Explain why a universe selected today omits failed or delisted instruments.

## Research status

The synthetic PCA experiment and automated tests run locally. A real-data result requires successful provider access and review of the downloaded manifest. Do not describe synthetic performance as evidence of trading profitability. PCA uses NumPy SVD directly; scikit-learn and Numba are not required for this implementation. Parameter sensitivity and uncertainty estimates do not remove multiple-testing bias.

Provider API reference: https://ranaroussi.github.io/yfinance/reference/yfinance.price_history.html

Local verification: 39 automated tests. The live Yahoo dependency installation was blocked by package-server TLS certificate verification, so no real-market result is claimed. The provider adapter has an offline response-contract test.
