# Verification record

The local Python 3.12 suite passed **31 tests in 7.08 seconds**. It covers the hand-calculated cash oracle, signed corporate actions and delayed settlement, weekend borrowing, state boundaries, Kalman arithmetic, break persistence, input rejection, snapshot hashes, atomic pair batches, missing opens, tradability flags, journal idempotency, corrections, and future-data mutations.

A fresh local Git checkout independently generated the full 20-instrument, 1,500-session market and reproduced **all 13 canonical table hashes and every reported metric**. The source hashes matched run `862d4da03d37813e`. Local reproduction used the installed locked Python packages. GitHub separately installed dependencies into a clean Ubuntu environment, including PyArrow, and passed the original 29-test suite in [workflow run 47685078866](https://github.com/harshikbenz/Statistical-Arbitrage/actions/runs/47685078866). The final commit adds two execution-loop action regressions.

The bundled paper journal contains 20 historical synthetic sessions. Repeating the final session appended no duplicate events. Its daily equity agrees with the batch simulation. Forward ETF observations remain at zero.

The HTML report references five verified local figures. `manifest.json` records the published source revision, exact source hashes, environment, runtime, memory and input hashes. The full canonical tables can be regenerated locally with the README commands. The bundle includes selected table excerpts and the complete metrics, cost stress, attribution summary and replay journal.

## Remaining release work

The real ETF study and its action-provenance checks require a permitted raw-price snapshot. Forward comparison requires future observations to arrive. The current practice calendar deliberately includes every weekday. The supplied adapter requires a real exchange calendar for ETF use.

The implementation has automated evidence for the core accounting and chronology gates. Full conformance to every interface and artifact detail in the original brief remains a review task. In particular, malformed-input handling currently raises a row-specific error rather than writing a separate quarantine table, and model/order records use dataclasses and dictionaries instead of a fully immutable typed boundary for every module. These engineering items and the missing ETF evidence keep this at version 0.1.0.
