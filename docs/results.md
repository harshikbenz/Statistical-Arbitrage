# Interpreting the implementation
The measured synthetic result card is in [evidence/summary.md](../evidence/summary.md). Regenerate the full ledger, pair-model table, per-close decisions, entry/exit orders, rejection records, bootstrap intervals and HTML figures using make demo. The run identity covers the source files, input hashes and resolved configuration.

## Release status against the brief
| Area | Evidence and boundary |
| --- | --- |
| Data and schema | Seeded 20-name panel, canonical calendar, separate action table, immutable CSV snapshots with SHA-256; malformed rows fail validation. The public adapter accepts a local licensed bundle. |
| Research | Selection on past completed observations, explicit OLS and Engle–Granger settings, adjusted p-values, half-life and every tested/rejected pair. The last 252 sessions are chronologically separated. |
| Trading and ledger | Next-open atomic fills, decision-time lagged liquidity, cash and units, weekend borrow, ex-date entitlements, splits, stale marks, delayed exits, fee/slippage reconciliation. Risk limits apply at accepted entry; subsequent price moves can change exposure. |
| Evaluation | Four variants, cash/equal-weight/fixed-pair benchmarks, paired moving blocks, cost and capital stress, net and gross curves, attribution, rejection diagnostics, full grid and saved configuration. |
| Paper tracking | Registered immutable code/config and replay parity. Provider observations are supplied as snapshots. Forward data collection needs an actual source and future sessions. |
| ETF integration | Predeclared universe and import contract ready. Actual action checks, empirical results and independent licensed-panel replay await an eligible dataset. |
| Storage | Every portable run emits CSV. With the pinned Arrow extra installed, tables are also emitted as Parquet. The original local environment had no PyArrow wheel, so the measured local evidence uses CSV. |
| Deployment | The program runs locally on demand. GitHub Actions is configured to install the full package and run the tests. No live trading, background market feed or unattended job is configured. |

## Implementation choices and limitations
The fixed and adaptive models use exactly the same selected pairs. The monitor's streak counts only observed consecutive close-time deviations on the same side. Exits consume liquidity and may take several days. A fold that cannot liquidate at an executable open ends as incomplete. This strict boundary makes the capacity failures observable. Equal-weight buy-and-hold ends at the final mark and includes entry costs; the pairs portfolio pays exit costs as well.

Aggregate gross and net exposure can drift after an entry. Realized financing, queue position and intraday legging risk cannot be inferred from daily bars. The bootstrap estimates uncertainty conditional on this strategy path. The planted break control fixes a model immediately before the shock and reports its alarm delay alongside a pre-break in-sample control. That control is a diagnostic and does not estimate a market false-alarm rate. Independent walks also compete in the same screening groups.

Calendar availability and membership quality depend on the data provider. Hypothesis compatibility with integrated price levels and real distributions needs review on the licensed snapshot. The synthetic sample is unsuitable as evidence of returns on ETFs. The next research experiment is to run the registered protocol on the declared ETF panel and inspect the largest contribution alongside its cost breakdown.
