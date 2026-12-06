# Build the intuition, then read the code
## 1. The problem
Suppose two funds own broadly similar assets. Their prices may move together, yet one may temporarily become expensive relative to the other. Can we define that gap using past observations, wait for a large deviation, and earn enough from convergence to cover costs? A second question asks whether letting the hedge change each day or pausing after a persistent break improves the result.

## 2. Start with cash and units
In the VS Code terminal, run `make tiny`. Read statarb/tiny.py beside statarb/simulation/accounting.py. Start with $1,000. Buy ten Y shares at $10 and sell five borrowed X shares at $20. The $100 purchase and $100 sale cancel in cash. Now Y rises to $11 and X falls to $19. Your long gains $10. Buying the five borrowed shares back costs $5 less. Account equity is $1,000 + $110 − $95 = $1,015. Closing both legs moves that $15 into cash. In tests/test_tiny.py, change the fee argument to 1 and trace why four fills cost $4. The order is an intention. The fill is the transaction that changes the account.

## 3. Learn what a spread measures
Try Y = 10 + 0.8X + residual. When X is 100 and Y is 93, the fitted value is 90 and the residual is +3. If the training residual mean is 0 and its standard deviation is 1.2, z = 2.5. The baseline sells the expensive spread: short one unit of Y for every 0.8 units bought of X. The hedge describes units; the two dollar values can differ. A losing path is easy to imagine: Y keeps rising while X stays still.

Daily-return correlation identifies pairs worth testing. Engle–Granger tests whether a fitted linear combination of price levels is stationary under its assumptions. In research/formation.py trace prices → OLS slope → residual → cointegration p-value → multiple-test adjustment. Benjamini–Hochberg addresses testing many candidates within a formation window. An AR(1) coefficient of 0.9 means an expected deviation retains 90% of its size each session. Solve 0.9^h = 0.5 to get a half-life near 6.6 sessions. A p-value supplies a screen, never a promise that the next deviation will close.

## 4. Follow one genuine simulated decision
Open evidence/orders_sample.csv and evidence/fills_sample.csv. Match order_id across the two. Read the first pair's common batch, decision timestamp and eligible open, then compare intended versus filled quantities and each leg's fee. Stop in simulation/engine.py at account.fill (the local variable is a). Step through both legs. A 5 bps buy adjustment multiplies the raw open by 1.0005. A 1 bp commission charges 0.0001 of the execution notional. Short borrow accrues over calendar days. Check one ledger row using cash + signed position value + unsettled dividends = equity.

## 5. Understand the experiment
At a fold boundary the researcher sees the previous 252 completed sessions. Up to five pairs trade for 63 sessions. At a close the state machine can enter, hold, exit, stop, or time out. Earliest execution is the next scheduled open. A missing open may defer both legs. An unavailable close keeps the last mark and is flagged. Zero volume reported after close cannot retroactively block that morning's simulated fill.

Read strategy/signals.py and change the input z in a debugger. At z = −2.0 a flat baseline stays flat; at −2.01 it enters long if other checks pass. A long position exits when z reaches −0.5. A close beyond ±4 triggers a risk exit. Its execution price can still be worse the next morning.

The 12 threshold combinations compete on chronological development folds. A freeze file records the winner before the final 252 sessions are processed. The baseline freezes its slope inside each fold. The adaptive model first predicts the slope, scores today's surprise, and then updates the slope for future decisions and new sizing. A separate fixed-model alarm fires after five consecutive large deviations of the same sign. Compare all four combinations on the same dates.

## 6. Read the research evidence
Open the generated report.html in a browser. Net equity includes slippage, fees and borrow. Drawdown measures the drop from the highest equity so far. Turnover measures how much notional changed hands relative to account value. In stress.csv, investigate what happens if slippage rises to 20 bps or fills arrive a day later. Read the reason for each incomplete capacity run. Confidence intervals resample adjacent days in blocks, preserving some short-run dependence.

## 7. Do three pieces of research yourself
1. Before opening a fill record, calculate its expected price and fee from the order side and raw open. Compare to at least six decimal places.
2. Run the future-mutation test. Move the mutation boundary one day and predict which outputs should remain identical. Explain why changing tomorrow's bar cannot change today's order.
3. Copy the config, change only the seed, and set a new dataset directory. Generate and run the second practice market. Compare trade count, drawdown and costs. Write three sentences explaining which conclusion depends on the simulated path. Keep the original holdout registration intact.
