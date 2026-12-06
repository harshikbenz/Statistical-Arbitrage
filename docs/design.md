# Design and implementation checklist
The problem is whether a temporary price gap between economically related ETFs closes often enough to pay for trading and short borrowing. Compare a frozen regression and an adaptive slope, each with and without a break alarm. Use simulated prices with known relationships to debug the experiment before interpreting any market result.

Build sequence: prove a manually specified two-leg round trip; validate raw sessions and action metadata; screen using trailing data; convert a close into a next-open instruction; evaluate disjoint development folds; freeze parameters and evaluate four matched variants; archive every model and decision; replay a journal one close at a time.

A single account owns all cash. An executor sees only opening prices and lagged volume. Formation takes a history slice. The report reads saved tables. The journal uses immutable SQLite events with a unique key. No brokerage or employer data is involved.

Fold policy: reserve the last open of each trading block for liquidation, block later entries, and abort publication if liquidation fails. Cash starts afresh per validation fold; compound daily returns for validation ranking. Holdout equity carries across folds. Costs apply on each leg and on liquidation. Exits limited by ADV may take multiple sessions.
