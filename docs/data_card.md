# What the prices mean
The offline fixture contains 20 invented instruments over 1,500 Monday–Friday practice sessions starting 5 January 2015. US exchange holidays are included as ordinary sessions in this artificial calendar. Each of the first five X/Y pairs shares a random-walk driver and an AR(1) deviation with persistence 0.87. Y has intercept 15 and slope 0.85 + 0.03 × pair index. At the midpoint pair 00's slope increases by 0.25 and pair 01's innovation scale doubles. The remaining five groups of two paths are independent random walks. Sector-like screening groups each contain four instruments, including distractors. Coefficients and noise distributions are visible in data/snapshot.py. Results depend on seed 1729. The research model receives prices and group labels only.

## Real ETF protocol
The declared panel in etf-universe.csv has 25 contemporary listings. Requested study period is January 2016 through December 2025 inclusive, subject to actual coverage. Treat the selection as survivor-biased. Provide inception, ticker history and last eligible session from the provider, and log unavailable or closed funds. The benchmark is SPY. At publication no licensed historical panel or verified historical membership file was supplied. No ETF backtest has been run.

## Import your own permitted snapshot
Prepare five files in one directory. All CSVs have headers. Use the generated practice files as format examples. Keep vendor files and keys outside Git.

| File | Required fields |
| --- | --- |
| bars.csv | instrument_id, session, open, high, low, close, volume, source, open_available_at, close_available_at |
| instruments.csv | instrument_id, symbol, group, currency, calendar, tick_size, lot_size, listing, delisting |
| calendar.csv | session, open_available_at, close_available_at |
| actions.csv | id, instrument_id, session, known_at, type, value, payment |
| source.json | source, license, basis, actions_complete, benchmark |

Use stable IDs, dates YYYY-MM-DD and explicit UTC timestamps. For a Tiingo export, use raw open/high/low/close/volume. Map splitFactor to new shares per old share, and divCash to cash per entitled share. Obtain as-of announcement timestamps independently when necessary. Supply an exchange calendar including holidays, early closes and timezone conversions. Leave absent prices empty. Volume is an integer. A zero reported after close is unavailable to that morning's fill. Execution uses prior 20-session ADV. The adapter does not infer a nontradable-open flag from completed daily volume.

For example, source.json can contain {"source":"licensed EOD export, retrieval date and URI","license":"local research only","basis":"raw","actions_complete":true,"benchmark":"stable-ID-for-SPY"}. Use an empty, header-only actions table only if the provider confirms there were no actions. Record split ratios and per-share dividend amounts independently of adjusted price series. Unknown payment date settles on ex-date. Verify one actual split and distribution against the provider before interpreting the real study.

Run `statarb import-csv --source /path/to/bundle --dataset data/etf-study` then `make reproduce`. The importer validates before publishing and refuses to overwrite a snapshot. A revision gets a new directory and a config pointing to it. Each run checks all input hashes before research begins. Data rights determine whether a reviewer may receive your snapshot.
