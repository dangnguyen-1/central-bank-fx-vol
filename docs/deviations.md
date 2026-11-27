
## 2026-11-27: Clarifications of the time-convention test (roadmap 9.6), set before it was run
- Ordinary week, per pair: Monday-Friday week with no scheduled meeting of the four banks (local decision date or New York announcement date), no US payrolls or CPI release, no unscheduled action, no weekday without a BFIX fixing, no public holiday in the pair's centre (TARGET / England / Japan), and a London-close overnight vol on all five weekdays.
- Ratio of mean vols (not variances), per pair and calendar year, 2007-06-01 to the frozen end date.
- Pair-years with fewer than 3 ordinary weeks are excluded from the median (shown in the table, and the median with all pair-years is also reported).
- The pre-registered thresholds (0.75 / 0.85) are unchanged.

## 2026-11-27: H2 failed; method investigation as required by the pre-registration
- Result (pre-registered test): FOMC mean EP not significantly different from zero in any pair or pooled, calendar convention (EURUSD -4,876 bp^2, p = 0.13; USDJPY -1,451, p = 0.57; GBPUSD -1,645, p = 0.46; pooled -2,666, p = 0.27; same conclusion under the business-day convention). H2 is not supported.
- Investigation (search for errors, not for a passing specification): the ten most negative FOMC event premia were inspected. All are well-known policy surprises (2009-03-18 QE, 2010-09-21, 2011-09-21 Operation Twist, 2013-06-19 taper signal, 2013-09-18 no taper, 2021-06-16 dot plot, 2022-01-26, 2022-07-27), with windows containing only the FOMC statement and spot levels consistent with the recorded moves. No timing, data or construction error found.
- Descriptive diagnostics (not tests; computed after seeing the result): median EP / base IV positive in every pair (EURUSD 0.39, GBPUSD 0.45, USDJPY 0.55); share EP > 0 61-66%; dropping each pair's 5 (10) most negative events makes all means positive; P4 (2022-2023) strongly negative in every pair. Interpretation: the typical FOMC meeting is priced above its realized variance, but a few large surprises make the mean premium negative and insignificant.
- Conclusion: method not at fault; non-Fed results (H3) are interpreted with this H2 outcome stated alongside.
