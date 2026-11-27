# What Do FX Options Charge for Central Bank Meetings?

**Event volatility premia for the Fed, ECB, Bank of Japan and Bank of England in EURUSD, USDJPY and GBPUSD overnight options, 2007–2026**

*Pre-registered study. Decisions fixed in advance: [docs/preregistration.md](preregistration.md). Every later change, with its date and reason: [docs/deviations.md](deviations.md). Data notes: [docs/data_log.md](data_log.md).*

---

## 1. Introduction

Overnight FX options price the next day's volatility, so on the eve of a central bank meeting their price shows how much movement the market expects from the announcement. Comparing that price with the move that follows answers a simple question: **is meeting insurance overpriced or underpriced?** Prior work has studied this mainly for the Fed. This project measures it, with identical methods, for four central banks, each in its own currency pair, and the Fed in all three.

**Main findings** (London-close snapshots, calendar-day convention, 2007–2023 unless stated):

1. **Options price every central bank's meetings** (H1). Overnight implied variance on meeting windows exceeds its ordinary level by 0.7 to 1.6 ordinary days, significant for all four banks in every pair.
2. **The Fed benchmark fails** (H2). The FOMC event premium is negative and not significant in all three pairs. The typical FOMC meeting is priced above its realized variance (median premium +0.4 to +0.55 days, 64% of events positive), but a few large policy surprises, such as the March 2009 QE expansion, the 2013 taper signal and the 2022 hiking cycle, make the mean negative.
3. **ECB meetings are reliably overpriced** (H3). The ECB premium in EURUSD is +0.89 ordinary days, significantly larger than the FOMC's in the same pair (+1.68 days). It passes the placebo test (p < 0.001), holds in three of four robustness checks, and is **confirmed in the 2024–2026 holdout** (+1.06 days; +1,889 bp², p = 0.002; 94% of meetings positive).
4. **Selling meeting straddles does not pay overall** (Q4): −2.3 bp per trade at the bid, with strong negative skew. It pays for the ECB (+4.4 bp) and loses for the FOMC (−9.7 bp), consistent with the event premia. Meeting days do not beat ordinary days.

92 strategy variants were backtested on the main sample, plus 14 on the holdout (106 in total); all are listed in [docs/trial_log.csv](trial_log.csv).

## 2. Background and prior work

An overnight at-the-money straddle pays the absolute move in the exchange rate between the snapshot and the next day's 10:00 New York expiry. Its price, through the implied vol, is the market's expectation of that move, plus any premium sellers demand for bearing the risk. On ordinary days FX implied vol tends to exceed realized vol (a volatility risk premium; Della Corte, Ramadorai and Sarno, 2016). Scheduled announcements concentrate risk in a known window, so options can price them separately from ordinary days (Wright, *Event-Day Options*; Kelly, Pástor and Veronesi, 2016, for political events).

For the Fed, prior work documents pricing of FOMC announcements in equity and currency markets (Lucca and Moench, 2015; Mueller, Tahbaz-Salehi and Vedolin, 2017; Lin, Taylor, Wang and Xu, 2025), and the Fed's influence on other countries' markets (Brusa, Savor and Wilson). **[Check each reference's exact claim and year before citing; see the roadmap's Appendix F.]** This study's contribution is to measure the event premium for the ECB, BoJ and BoE with the same windows, baselines and tests as for the Fed, and to compare each with the Fed *within the same currency pair*, which removes differences in pair liquidity and vol levels.

## 3. Data and timing

**Data.** Bloomberg overnight, 1-week, 2-week and 1-month ATM implied vols (bid, ask, mid) at the London (BGNL) and New York (BGN) closes; spot at both closes; and the 10:00 New York BFIX fixing, for EURUSD, USDJPY and GBPUSD, September 2006 to the frozen end date of 17 November 2026 (33 tickers). Meeting calendars for all four banks were built from each bank's official pages (800 announcements, including 30 unscheduled actions); US payrolls and CPI dates from the BLS archives; holidays from the `holidays` package (TARGET, England, Japan, plus Tokyo's year-end bank holidays).

**Data quality.** PX_LAST equals the bid-ask midpoint exactly; bid-ask quotes behave as genuine rather than indicative (width unchanged day to day on only 10–30% of days). One outlier was removed in 445 candidates. Every BFIX move of more than 2% from the previous close was a known market event. Details: [docs/data_log.md](data_log.md).

**Timing.** An option snapped on day *d* captures an announcement if it falls after the snapshot and at or before 10:00 New York on the expiry date. With London-close snapshots (13:00 New York, 14:00 in clock-change weeks, 17:00 on Fridays), FOMC statements fall in the same-day window, ECB and BoE announcements in the previous day's window, and BoJ announcements, made in the Tokyo morning, in the previous New York evening's window. Every event's window was verified against this rule, and 15 unit tests cover the edge cases.

**Time convention.** Bloomberg does not publish how it annualizes overnight vol. The pre-registered Friday test settled it: Friday overnight vols in ordinary weeks are 0.61 times Monday–Thursday vols (median of 60 pair-years; interquartile range 0.59–0.64), which is a calendar-day convention (1/365 per day). **Calendar days are primary; business-day results are reported alongside** (D4). The choice matters: the business-day convention raises every straddle price by about 20%.

**Exclusions and counts (D6).** Events are excluded if the FOMC statement came at 12:30 (8 per pair) or in a clock-change week (24 per pair), if another bank's meeting shares the window (overlaps: BoE 123, ECB 96, BoJ 33, FOMC 54 per pair; mostly ECB–BoE same-Thursday meetings before 2015 and BoE announcements the morning after an FOMC), or if the window spans a weekend or foreign holiday. **Eligible main sample: 471 pair-events** (FOMC 185 across three pairs, ECB 74, BoJ 152, BoE 60). **Holdout (2024 on): 57** (FOMC 15, ECB 16, BoJ 19, BoE 7).

## 4. How much options charge (Q1, Q2)

**Overnight vol spikes in every bank's meeting window, to 1.3–1.5 times its baseline** (Figure 1), then falls back. The dips at days −3 and +2 are Friday windows, at about 0.6 times midweek, the same ratio the Friday test found.

*Table 1. Event measures, main sample (ordinary days of implied variance; EP also in bp², HC1 p-values; pooled FOMC clustered by meeting date).*

| Bank | Pair | N | Mean M | EIV / base IV | ERV / base IV | EP / base IV | EP (bp²) | p |
|---|---|---|---|---|---|---|---|---|
| FOMC | EURUSD | 62 | 1.99 | 0.99 | 1.78 | −0.79 | −4,876 | 0.13 |
| FOMC | USDJPY | 59 | 2.24 | 1.24 | 1.15 | +0.09 | −1,451 | 0.57 |
| FOMC | GBPUSD | 64 | 1.68 | 0.68 | 0.94 | −0.27 | −1,645 | 0.46 |
| FOMC | pooled | 185 | 1.96 | 0.96 | 1.29 | −0.33 | −2,666 | 0.27 |
| ECB | EURUSD | 74 | 2.62 | 1.62 | 0.73 | +0.89 | +1,060 | 0.18 |
| BoJ | USDJPY | 152 | 2.06 | 1.06 | 0.93 | +0.13 | +1,348 | 0.23 |
| BoE | GBPUSD | 60 | 1.71 | 0.71 | 0.47 | +0.24 | +1,352 | 0.11 |

**H1 holds:** implied event variance is significantly positive for every bank and pair, under both conventions.

**H2 fails:** the FOMC premium is not significantly positive in any pair, and its point estimates are mostly negative. As the pre-registration required, the method was investigated before the non-Fed results were read. The ten most negative FOMC premia are all well-known policy surprises (2009-03-18 QE expansion; 2010-09-21; 2011-09-21 Operation Twist; 2013-06-19 taper signal; 2013-09-18 no taper; 2021-06-16 dot plot; 2022-01-26; 2022-07-27), with correctly timed windows and nothing else in them. No error was found. Descriptively, the median FOMC premium is positive in every pair (+0.39 to +0.55 days), and dropping each pair's five most negative events makes all three means positive: **the typical FOMC meeting is overpriced, but rare large surprises outweigh it.** The 2022–2023 hiking cycle was the worst period for FOMC insurance sellers.

**H3:** under the primary convention, none of the non-Fed premia is significant in bp², though all three are positive; under the business-day convention all three are significant. The **within-pair comparison is the cleaner test**, and it singles out the ECB: its normalized premium exceeds the FOMC's in EURUSD by **+1.68 days** (95% interval 0.60 to 2.84), significant under both conventions. BoJ − FOMC (+0.04) and BoE − FOMC (+0.51, interval −0.19 to 1.25) are not significant.

The normalized and bp² results differ for the ECB because a mean in bp² is dominated by high-volatility periods, while normalizing weights each meeting by its own baseline. Both are reported; Sections 6 and 8 show which one the luck checks and the holdout support.

## 5. What explains the differences (Q3, exploratory)

**Information meetings are priced as bigger events, and correctly so.** Implied event variance is higher at meetings with projections or reports: FOMC +0.70 days pooled (interval 0.19 to 1.28), BoJ +1.14 days at Outlook Report meetings; the ECB's +0.68 is not significant, and the BoE shows none (its Inflation Report came out a week after the decision until August 2015). But **the event premium shows no difference** for any bank (FOMC pooled: 0.00): the extra variance priced at information meetings is matched by extra variance realized.

**Periods (H4(b)):** for the FOMC, normalized implied event variance is *lower* in the active-policy periods P1 and P4 than in the near-zero-rate period P2 (−0.70 days pooled, interval −1.26 to −0.19), the opposite of the prediction. A likely reason is the normalization: in crisis and hiking periods ordinary days were already volatile. The BoJ shows the predicted direction (+1.23 days), driven by 2022–2023 (Figure 4), when markets were betting on an end to yield curve control. Nervous markets raise implied event variance only for the BoJ. US data releases share FOMC windows too rarely (3 events per pair) to matter.

Q3 is pre-registered as exploratory and runs many comparisons; these are patterns, not confirmed effects. **[Check table2_groups.csv for the final BoJ and BoE values after the clock-change correction.]**

## 6. Trading test (Q4)

**S1** sells one overnight ATM straddle at the bid before each eligible meeting and holds it to the 10:00 expiry; **S2** does the same on every clean day.

*Table 3 (excerpt). S1 and S2, calendar convention, at the bid.*

| Strategy | Trades | Mean (bp) | Median (bp) | Hit rate | Skew | Worst (bp) | Sharpe (annual) |
|---|---|---|---|---|---|---|---|
| S1 FOMC (all pairs) | 185 | −9.66 | +2.49 | 55% | −2.13 | −302 (2009-03-18) | −0.57 |
| S1 ECB | 74 | +4.35 | +11.96 | 65% | −1.01 | −111 | +0.25 |
| S1 BoJ | 152 | +2.75 | +7.69 | 60% | −1.05 | −247 (2022-12-19) | +0.17 |
| S1 BoE | 60 | −0.34 | +7.02 | 57% | −0.75 | −115 | −0.02 |
| **S1 combined** | **471** | **−2.27** | **+7.33** | **58%** | **−1.83** | **−302** | **−0.24** |
| S2 EURUSD | 2,532 | +1.33 | +5.07 | 58% | −0.91 | −172 | +0.54 |
| S2 USDJPY | 2,437 | +1.67 | +6.62 | 59% | −1.21 | −264 | +0.59 |
| S2 GBPUSD | 2,528 | −1.52 | +3.40 | 55% | −2.52 | −484 (2016-06-23) | −0.56 |

**Selling meeting insurance wins most of the time but loses overall**, the classic short-volatility profile: a positive median and 58% hit rate, against a strongly negative skew and a worst night of −302 bp. Profits **follow the event premia**: the ECB and BoJ are profitable at the bid, the FOMC loses. Figure 5 shows the FOMC line falling in steps at March 2009, mid-2013 and 2022. **Meeting days do not beat ordinary days** in any pair: S1 minus S2 is −5.5 bp in EURUSD (interval −15.5 to 3.1), −1.4 bp in USDJPY and −2.9 bp in GBPUSD, none significant. The breakeven cost multiplier for S1 combined is **0.67** of the quoted half-spread (Figure 6): the strategy would only pay if trading costs were at most two-thirds of the quoted half-spread. For the ECB (1.77) and BoJ (1.39) it is above 1, so they survive the quoted bid; the BoE (0.96) is just below, and the FOMC loses even at the mid (0.00).

**The ten largest losses** are all policy surprises: the March 2009 FOMC QE expansion (three of the ten, one per pair), the BoJ's December 2022 widening of its yield-curve-control band, the FOMC's December 2008 cut to a 0–0.25% range (two pairs), the BoJ's October 2014 expansion of easing, the June 2013 taper signal, the September 2010 QE2 signal and the September 2011 Operation Twist. **[Verify each description against the statement and news coverage.]**

**Luck checks** (Section 15 of the roadmap):

- **The ECB premium passes all of them:** bootstrap interval 0.37 to 1.41 by event and 0.34 to 1.35 by calendar year; placebo p < 0.001 (the actual value lies beyond all 1,000 placebo results, which average 0.03).
- **The BoE premium equals its placebo mean** (0.244 vs 0.246): ordinary GBPUSD days on the same weekday carry the same premium, so there is no BoE-specific effect.
- **FOMC S1 losses are reliable across years** (year-bootstrap interval −17.3 to −2.3 bp per trade), though not by event.
- **No bank's S1 P&L beats its placebo days.**

## 7. Robustness and limitations

*Robustness of the normalized event premium (holds / weakens / reverses, rule fixed before running).*

| Check | FOMC pooled | ECB | BoJ | BoE |
|---|---|---|---|---|
| Main | −0.33 | **+0.89** | +0.13 | +0.24 |
| R1 New York close | — | +0.88 holds (bp² p = 0.02) | +0.19 holds | −0.06 weakens |
| R2 no BFIX (London close to London close) | −0.37 holds | +0.23 **weakens** | +0.04 weakens | −0.01 weakens |
| R3 median baseline | −0.63 holds (interval −1.30 to −0.03) | +0.65 holds (0.07 to 1.23) | −0.16 weakens | −0.15 weakens |
| R4 from 2010 | −0.25 holds | +1.03 holds (bp² p = 0.047) | +0.08 holds | +0.29 holds |

The ECB premium holds except under R2. R2 extends the realized move about two hours past the option's expiry; the ECB press conference runs from about 08:30 New York, so ECB-day volatility evidently continues after 10:00, and R2 counts variance the option never priced. The premium is therefore real for the option as traded, but depends on measuring to its expiry. The FOMC's negative premium holds in every check. The BoJ and BoE results are not robust.

**Limitations.**
- Bloomberg snapshot vols and bid-ask quotes are composites and may differ from executable dealer prices.
- The vol convention is inferred (Friday test), not published; results are shown under both.
- Straddles are priced with the ATM-forward approximation (forward ≈ spot), not Bloomberg's pricer.
- The exact snapshot times were not confirmed with Bloomberg's snapshot-time field or DES screens. **[Remove this point if those records exist.]**
- Windows touching holidays in the non-USD centre are excluded, since Bloomberg publishes no single holiday rule for the overnight expiry.
- Trades are not delta-hedged, so P&L includes directional risk.
- Exclusions (overlaps, clock-change weeks, 12:30 FOMC statements, weekend and holiday spans) shrink the sample and may differ systematically from included events; the 12:30 meetings were press-conference meetings with projections. Unscheduled actions are excluded by design.
- Actions outside the four banks' calendars are not excluded: e.g. the reported Japanese currency intervention on the evening of 1 May 2024 coincides with the holdout's worst FOMC USDJPY trade.
- Information meetings did not release projections within the window for the FOMC before April 2011 or the BoE before August 2015.
- FOMC results in non-USD pairs include any news about the other currency in the same window. BFIX history starts in 2007.
- 92 strategy variants were run on the main sample; isolated significant results (for example BoJ S1 at the New York close, +10.1 bp) should be read against that count.

## 8. Holdout and conclusion

**Holdout (2024-01-01 to 2026-11-17, run once).** With 57 pair-events, the holdout speaks mainly to direction, and it matches the main sample:

- **ECB: confirmed and stronger.** Premium +1.06 days (+1,889 bp², p = 0.002); 94% of meetings positive; realized event variance below ordinary (−0.29 days); S1 +8.0 bp per trade with a 69% hit rate and positive skew.
- **H1 holds** for every bank (all implied event variances significant).
- **FOMC:** S1 loses again (−18.3 bp per trade), mostly from the 1 May 2024 USDJPY window, which coincides with a reported Japanese intervention. **[Confirm.]**
- **BoJ and BoE:** no reliable evidence, as before. The BoJ's worst holdout trade was its July 2024 rate hike.
- Ordinary days (S2) lost money in all three pairs in 2024–2026.

**Answers to the four questions.**

1. **Do options price central bank meetings?** Yes, all four, by 0.7 to 1.6 ordinary days of variance.
2. **Is meeting insurance overpriced?** For the ECB, yes: robustly, out of sample, and significantly more than the Fed's in the same pair. For the Fed, no: the typical meeting is overpriced, but rare large surprises make it underpriced on average. For the BoJ and BoE, there is no reliable evidence either way.
3. **What explains the differences?** Information meetings are priced higher, and correctly; the main differences are between banks, not meeting types.
4. **Can it be traded?** Not as one strategy across banks: selling all meeting straddles loses at the bid. Selling ECB straddles has been profitable in both the main sample and the holdout, with its costs well covered.

## Appendix

- Pre-registration: [docs/preregistration.md](preregistration.md)
- Deviations, with dates and reasons, including the H2 investigation and the clock-change overlap correction: [docs/deviations.md](deviations.md)
- Data quality, calendars, outlier review and the time-convention test: [docs/data_log.md](data_log.md); output/tables/data_quality.csv, friday_test.csv
- Formulas: the roadmap's Appendix B (event measures, straddle price, metrics)
- All tables: output/tables/; figures: output/figures/ (Source: Bloomberg; author's calculations)
