# Distance, ADF, rolling regression and OU

Run this separately registered development experiment from the project directory.

```sh
.venv/bin/python -m statarb.cli classical-study --config configs/baseline.yaml --out runs/classical-v1
```

Choose a new output name if that directory already exists. The final 252 sessions remain excluded. Four variants cross distance/cointegration selection with fixed/rolling hedging. All four use the established execution, costs, liquidity and accounting rules. This experiment fixes entry 2, exit 0.5 and maximum holding 20 before evaluation.

## Distance
Normalize each price path by its first formation price. Then average the squared differences. Two paths [10,11,12] and [20,22,24] normalize identically, giving zero distance. The selector ranks smaller distances first within the declared asset groups. It retains the hedge bounds, spread-variance and half-life checks. Correlation screens the cointegration variant. Distance ranking uses normalized raw prices in the cutoff share basis, so it differs from an academic total-return-price replication.

## ADF
The unit-root null describes a persistent stochastic trend. Read the p-values for X, Y and their first differences alongside those for the fitted spread. A low spread diagnostic p-value alone does not establish cointegration after estimating the hedge. Engle–Granger remains the screening test for that selector. The separate ADF outputs use a constant and AIC lag choice capped at three.

## Rolling hedge
Each close fits the preceding 63 completed closes, excluding the current observation. Today's prices are then scored against that fitted relationship. New trades use the new slope. Existing trades retain their shares until exit. Missing training observations block an entry and schedule an existing position's exit. Split events suspend the affected pair as in the original engine.

## Ornstein–Uhlenbeck
We estimate the discrete model s[t+1] = c + phi*s[t] + error. For 0 < phi < 1, the continuous-time OU parameters in session units are speed = -log(phi), equilibrium = c/(1-phi), and diffusion = residual_sd*sqrt(2*speed/(1-phi^2)). Half-life is log(2)/speed. A phi of 0.9 therefore implies about 6.58 sessions. Invalid persistence produces an explicit reason. These are point estimates under the OU assumptions.

Open diagnostics.csv to trace a chosen pair's tests and OU estimate, signals.csv for each rolling slope and z-score, and comparison.csv for the four portfolios. ADF and OU diagnostics are explanatory outputs. They add no extra parameter search.

References
- https://www.statsmodels.org/stable/generated/statsmodels.tsa.stattools.adfuller.html
- https://www.statsmodels.org/stable/generated/statsmodels.tsa.stattools.coint.html

The next extension is PCA residual portfolio construction. The vectorized parity engine, Yahoo adapter and interactive Plotly report also remain to be implemented.
