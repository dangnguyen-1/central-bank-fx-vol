# Pre-registration

Project: What Do FX Options Charge for Central Bank Meetings?
Event volatility premia for the Fed, ECB, Bank of Japan and Bank of England in EURUSD, USDJPY and GBPUSD overnight options.

These decisions are fixed before any analysis is run. The commit timestamp of this file is the record. Any later change goes in `docs/deviations.md` (date, original decision, new decision, reason); this file is not edited after the first commit.

**State of the data at this commit.** The Bloomberg data has been downloaded (`data/raw/FX_Vol_Dataset.xlsx`, 5 tabs, 33 tickers). Only its structure has been inspected: tickers, fields, row counts, date ranges and how non-trading days are filled. No vols, returns, event measures or trading results have been computed.

## 1. Hypotheses

Notation as in the roadmap, Section 4.1: IV = σ² × τ (overnight London-close mid vol), RV = R², R = ln(S_T / S_0), baseline B(e) = clean days for the same pair among the 60 business days strictly before the event's snapshot date.

- Event multiple M_e = IV_e / mean_B(IV)
- Implied event variance EIV_e = IV_e − mean_B(IV)
- Realized event variance ERV_e = RV_e − mean_B(RV)
- Event premium EP_e = EIV_e − ERV_e = (IV_e − RV_e) − mean_B(IV − RV)

**H1 (Q1).** Implied event variance is positive for all four central banks. Test: mean EIV_e > 0 per bank (and per pair for the FOMC).

**H2 (Q2, replication benchmark).** For the FOMC, the event premium is positive in all three pairs. If H2 fails, the method is investigated before the non-Fed results are interpreted.

**H3 (Q2, the new question).** For the ECB, BoJ and BoE, the sign of the event premium is not predicted. Each bank is tested two-sided; mean EP_e, its confidence interval, and the ratio of mean EIV to mean ERV are reported.

**H4 (Q3, exploratory).** Implied event variance is larger (a) at information meetings (FOMC with projections or press conference, ECB with staff projections, BoE with an Inflation Report or Monetary Policy Report, BoJ with an Outlook Report) and (b) in periods of active policy change (P1 and P4) than near-zero-rate periods. Q3 also compares the event premium across these groups and between calm and nervous markets (1-month implied vol below or above its median). Grouped averages with confidence intervals; never more than one grouping at a time.

**H5 (Q4).** Selling one overnight ATM straddle at the bid before each eligible meeting earns a positive average profit after costs for banks with a positive event premium, and per-trade profit on meeting days is higher than on clean days (S1 vs S2).

## 2. Decisions

**D1: Sample.** Events from 1 June 2007 to the frozen end date of the data pull, **17 November 2026** (last date in every series).

**D2: Snapshot source.** Primary: London close (BGNL) for all four banks. Robustness: New York close (BGN) for the ECB, BoJ and BoE (it cannot capture the FOMC).

**D3: Window and expiry rules.** As in roadmap Section 3.5. The expiry date of an overnight option snapped on day d is the next weekday after d on which the pair's BFIX fixing has a value. Windows touching a holiday in the non-USD currency are excluded (D6(f)).

*Clarification, set before any analysis:* the BFIX tickers were pulled with calendar days and Bloomberg's default non-trading-day fill (previous value), so weekends and holidays repeat the last fixing instead of being blank. A weekday "has a BFIX value" unless all three fixings (EUR, JPY, GBP F100) are exactly unchanged from the previous calendar day; such days are treated as days with no fixing. Weekends are dropped from the BFIX series.

**D4: Time convention.** Both computed for every window: calendar days (τ = 1/365 per day) and business days (τ = 1/252 per business day). The primary convention is chosen by the Friday test (Section 3 below) before any event analysis. The event premium and all trading results are reported under both. Event multiples and within-pair comparisons do not depend on the choice.

**D5: Events.** Scheduled meetings only. Unscheduled announcements are listed separately and excluded from all estimates.

**D6: Exclusions from the main estimates.** An event is excluded if: (a) it is an FOMC meeting with a 12:30 p.m. statement (2011–2012 press-conference meetings); (b) it is an FOMC 2:00 p.m. statement in a clock-change week; (c) its window for that pair contains a scheduled meeting of another of the four banks (overlap, D8); (d) its window spans a weekend or a US holiday (expiry more than one calendar day after the snapshot); (e) required data is missing or fails a validity check; (f) the expiry day, or the day after the snapshot, is a public holiday in the non-USD currency's center (TARGET for EURUSD, England for GBPUSD, Japan for USDJPY). The reason for every exclusion is recorded; counts are reported by bank and reason.

**D7: Clean days and baseline.** Clean day: expiry one calendar day after the snapshot; no holiday in the non-USD center on the expiry day; no scheduled meeting of any of the four banks in the window; no US payrolls or CPI release in the window; no unscheduled central bank action in the window; valid data. Baseline B(e): clean days for the same pair among the 60 business days strictly before the event's snapshot date; baseline statistics use means; at least 20 clean days required, otherwise excluded under D6(e).

**D8: Overlaps.** Events excluded under D6(c) are reported in a separate "double events" table with the same measurements.

**D9: Prices.** Mid vol = PX_LAST (checked against the bid-ask average). Straddle prices use the at-the-money-forward approximation with forward ≈ spot (roadmap Appendix B.2).

**D10: Strategy S1 (primary).** For every eligible event, sell one overnight ATM straddle at the snapshot at the bid vol, notional 1 unit of spot, held to expiry, no delta hedging. Payoff = |S_T − S_0| / S_0; P&L = premium at bid − payoff, in basis points. FOMC events traded in all three pairs. Reported per bank, per pair and combined.

**D11: Strategy S2 (comparison).** The same trade on every clean day.

**D12: Holdout.** Events from 1 January 2024 onward are a holdout, analyzed once, after all other decisions and robustness checks are final, and reported separately.

**D13: Trial log.** Every strategy variant backtested is logged in `docs/trial_log.csv`; the total count is reported.

**D14: Statistical tests.** Per-bank means tested with heteroskedasticity-robust standard errors and a bootstrap over events (10,000 resamples). When pooling FOMC events across pairs, resample by meeting date. 5% significance, two-sided.

## 3. Time-convention test (roadmap 9.6), run before any event analysis

1. For each pair, take London-close overnight mid vols on ordinary weeks: drop any week with a scheduled meeting of the four banks, a US payrolls or CPI release, an unscheduled central bank action, or a holiday.
2. Compute the ratio of the average Friday vol to the average Monday-to-Thursday vol, by pair and year.
3. Rule: median ratio across pairs and years below 0.75 → calendar days (1/365) primary; 0.85 or above → business days (1/252) primary; in between → calendar days primary and the ambiguity reported.
4. Ratios and the chosen convention recorded in `docs/data_log.md` and the report.

## 4. Periods (roadmap 13.2)

| Period | Dates |
|---|---|
| P1 | June 2007 – December 2009 |
| P2 | January 2010 – December 2015 |
| P3 | January 2016 – December 2021 |
| P4 | January 2022 – December 2023 |
| Holdout | January 2024 onward |

## 5. Luck checks and robustness (roadmap 15–16)

**Placebo.** For each eligible event, replace its snapshot date with a randomly chosen clean day of the same pair and weekday within ±60 business days; recompute mean EP and mean S1 P&L per bank; repeat 1,000 times; p-value = share of placebo results ≥ the actual result.

**Robustness checks** (each run on the main event-premium and trading tables, with a holds / weakens / reverses summary):

| ID | Change |
|---|---|
| R1 | New York-close snapshot (BGN vols and spot) for the ECB, BoJ and BoE |
| R2 | No BFIX: realized move from London close to the next London close |
| R3 | Median instead of mean baseline |
| R4 | Drop events from 2007–2009 |
