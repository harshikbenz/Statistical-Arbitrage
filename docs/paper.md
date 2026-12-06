# Follow a frozen strategy one day at a time
The journal is an SQLite file. Each daily transaction writes inputs used by the models, prior and posterior slope, decisions, intended orders, simulated fills, and equity. The key combines date, event type and sequence number. Repeating the same input day leaves the count unchanged. A late correction appends a note referencing the original key. Preserve the original input snapshots for replay. Corrections never rewrite old decisions.

For the default synthetic seed, after the study has generated runs/baseline/freeze.json:

```sh
python -m statarb.cli paper-init --freeze runs/baseline/freeze.json --session 2019-10-17 --mode replay
python -m statarb.cli paper-step --session 2019-10-17
python -m statarb.cli paper-step --session 2019-10-18
python -m statarb.cli paper-status
python -m statarb.cli paper-correct --key 2019-10-17/daily --note "Example annotation on the replay"
```

For a prospective study, register a separate journal in forward mode before its first open. Use a permitted real panel, complete preceding formation history, and a calendar extending beyond the newest bar. Import an immutable new snapshot when each day's raw observations arrive, then point paper-step to that dataset. Provide the actual UTC receipt timestamp with --receipt. Earlier observations and the registered code must match their fingerprints. Invoke after close. The journal records the simulated opening event when the daily batch arrives; it does not observe an opening auction in real time. If an old input changes, annotate the correction and replay with the retained as-observed data for that day.

After 20 observed sessions run paper-status --reference runs/baseline (substitute the historical **real-data** run for a forward ETF journal). Compare daily turnover and costs per session, order-producing days, and peak-to-trough drawdown with care about the different period lengths. The included demonstration is historical synthetic replay. It has zero prospective ETF observations.
