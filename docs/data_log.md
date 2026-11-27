# Data log

## Bloomberg data
- Source: Bloomberg Terminal, pulled by the author; stored as data/raw/FX_Vol_Dataset.xlsx (not committed; Bloomberg data cannot be redistributed).
- 5 tabs, 33 tickers (90 series): IV NY (12 vol tickers, BGN), IV LDN (12, BGNL), Spot NY close (3, BGN, PX_LAST/OPEN/HIGH/LOW), Spot LDN close (3, BGNL), BFIX 10AM NY (3, F100). Each ticker is a block of columns: date, then its fields.
- Date range: 2006-09-01 to 2026-11-17 (frozen end date, D1). Vol and spot: 5,273 weekday rows each, no gaps or duplicate dates. BFIX: one row per calendar day from 2006-09-01, values from 2007-02-28.
- Non-trading days: BFIX pulled with calendar days and Bloomberg's default fill (previous value), so weekends and holidays repeat the last fixing (e.g. EUR F100 on 2019-12-25 equals 2019-12-24). Vol and spot carry genuine thin quotes on holidays such as 25 December and 1 January (not copies of the previous day). Handled as in D3 and D6.
- Snapshot-time records (TRADING_DAY_END_TIME_EOD) and DES screenshots: [to be added, or stated as a limitation].

## FOMC calendar (data/external/meetings_fomc.csv)
- Built by src/calendars_fomc.py on 2026-11-27 from federalreserve.gov: yearly pages fomchistorical<YEAR>.htm (2007-2020; entries labeled "Meeting", "Conference Call", "(unscheduled)" or "(notation vote)") and fomccalendars.htm (2021-2026). Only entries with a policy statement or press release are kept; release times read from each statement page ("For release at ...").
- 170 statements: 158 scheduled, 12 unscheduled. 8 scheduled meetings in every year 2007-2025 except 2020 (7: the 17-18 March meeting was replaced by the unscheduled 15 March meeting). 2026 has 7 (December 2026 is after the frozen end date).
- June 27-28, 2007: no statement link on the 2007 yearly page; added manually (decision 2007-06-28, 14:15).
- Release-time rule (roadmap 3.3) used for 76 rows where the statement page gives no time, mostly 2007-2012 scheduled meetings. For four unscheduled actions (2007-08-10, 2007-08-17, 2008-01-22, 2008-03-11) the rule time (14:15) is not the true time (e.g. 2008-01-22 was 08:30). Unscheduled actions are excluded under D5 and both windows around each are marked not clean, so their exact times do not affect any estimate.
- Unscheduled entries include notation votes with press releases in 2020 (19, 23, 31 March; 27 August, revised long-run strategy statement); treated as unscheduled central bank actions for D7.

## ECB calendar (data/external/meetings_ecb.csv)
- Built by src/calendars_ecb.py on 2026-11-27 from the ECB's year lists of monetary policy decisions (press/govcdec/mopo/<YEAR>/html/index_include.en.html) and of all press releases. Decisions named ecb.mpYYMMDD (from about April 2017) or prYYMMDD (before; accepted only from the decisions-only list).
- 198 rows: 194 scheduled (12 a year 2007-2014, monthly including August; 8 a year from 2015; 2006 from October only; 2026 has 7, December being after the frozen end date), 4 unscheduled.
- Times: 13:45 CET until 2022-07-20, 14:15 from 2022-07-21 (roadmap 8.1). info_meeting = Y in March, June, September, December (staff projections). press_conference = Y for every scheduled decision.
- Unscheduled: 2008-10-08 (coordinated cut, 13:00 CET; listed by the ECB among decisions, relabelled), 2010-05-10 (Securities Markets Programme), 2020-03-18 (PEPP), 2022-06-15 (ad hoc meeting). Times of the last three are approximate; both windows around each unscheduled action are marked not clean, so exact times do not affect estimates. Only ECB actions are listed; joint actions announced by other central banks (e.g. coordinated swap lines) are covered only where they appear in a bank's own calendar.
- Extra pr-named releases on decision days from April 2017 on (e.g. 2020-04-30, 2022-07-21) are ignored: they accompany decisions already in the calendar.

## US data releases (data/external/us_releases.csv)
- Built by src/calendars_us.py on 2026-11-27 from the BLS archive pages for the Employment Situation (bls.gov/bls/news-release/empsit.htm) and CPI (bls.gov/bls/news-release/cpi.htm). bls.gov blocks scripts (HTTP 403), so both pages were saved from a browser into data/raw/bls/ (not committed). Release dates are taken from the archive file names (empsit_MMDDYYYY, cpi_MMDDYYYY), so they are actual release dates, including shutdown delays; cancelled releases do not appear.
- 484 releases, 08:30 New York. 12 of each per year 2007-2024. 2025: no payrolls release in October (September report delayed to 2025-11-20, October report cancelled) and no CPI release in November (September CPI released 2025-10-24, October CPI cancelled). 2026: January-November (frozen end date 2026-11-17).

## Cleaning and checks (src/clean.py, roadmap 9.1-9.5), run 2026-11-27
- 33 tickers -> data/interim/daily_clean.parquet: 5,273 weekdays (2006-09-01 to 2026-11-17). No weekend rows in vol/spot tabs; 2,058 BFIX weekend rows dropped.
- Units (9.2): EURUSD 0.96-1.60, USDJPY 75.8-163.9, GBPUSD 1.07-2.11; JPY F100 in yen per dollar, matching USDJPY spot (no inversion). Vols in vol points.
- PX_LAST vs bid-ask mid (9.3): median |mid - PX_LAST| = 0 for all 24 vol series; PX_LAST is the mid (D9 holds as written).
- Bid-ask (9.4): no bid > ask, no non-positive values. Zero width on under 1.4% of days; width unchanged from the previous day on 10-30% of days (below 50%), so quotes are treated as genuine, not indicative.
- BFIX no-fixing rule (D3): 33 weekdays after BFIX begins (2007-02-28) set missing: 12 x 1 January, 7 x 25 December, plus 26 December, 2 January and Easter dates. BFIX missing before 2007-02-28 (start of the series).
- BFIX vs previous New York close > 2% (9.3): 52 pair-days, all major market events on inspection (Lehman 2008-09-15, Brexit result 2016-06-24, BoJ surprise easings 2013-04-04, 2014-10-31, 2016-01-29, BoJ YCC change 2022-12-20, yen interventions 2010-2011, 2015-08-24, March 2020, UK mini-budget 2022-09-23, 2024-08-05, 2025-04-03). Kept.
- Stale values (9.4): runs of 3+ identical PX_LAST under 2% of days for overnight vols. Runs over 5 days cut to their first value: largest in gbpusd_2w (80 days each source); overnight: usdjpy 21-24, gbpusd 5-12, eurusd 0.
- Outliers (9.4, 9.5): 486 candidates with robust |z| > 6 saved to data/interim/outlier_candidates.csv. Not removed yet: the removal rule needs all four bank calendars (no event in the window). To be done after the BoJ and BoE calendars are built.

## Bank of England calendar (data/external/meetings_boe.csv)
- Built by src/calendars_boe.py on 2026-11-27 from the MPC voting history spreadsheet (bankofengland.co.uk/monetary-policy; download blocked for scripts, saved from a browser to data/raw/boe/mpcvoting.xlsx, not committed). Dates from the 'Bank Rate Decisions' sheet: 316 meetings since 1997.
- 12 scheduled meetings a year 2007-2015, 11 in 2016, 8 a year from 2017; 2026 has 7 (December after the frozen end date). 12:00 London. All Thursdays except two post-election Mondays (2010-05-10, 2015-05-11).
- Six spreadsheet dates are the first day of a two-day meeting or the vote day rather than the announcement day; corrected: 2013-10-09 -> 10-10, 2014-04-09 -> 04-10, 2014-10-08 -> 10-09, 2015-05-08 -> 05-11 (election), 2015-06-03 -> 06-04, 2015-07-08 -> 07-09. Verified against the BoE press release of 10 October 2013 and the BoE's published 2015 MPC dates.
- Unscheduled: 2008-10-08 (coordinated cut), 2020-03-11 (emergency cut, 07:00), 2020-03-19 (special meeting) are in the spreadsheet and relabelled; 2022-09-28 (gilt market intervention, not an MPC decision) added manually. Times of the last two to verify; both windows around unscheduled actions are excluded.
- info_meeting = Y in February, May, August, November (roadmap 8.1). Note for H4: before August 2015 the Inflation Report was published separately, about a week after the decision (e.g. decision 2015-05-11, Inflation Report 2015-05-13); from August 2015 decision, minutes and report are released together at 12:00.

## Bank of Japan calendar (data/external/meetings_boj.csv)
- Built by src/calendars_boj.py on 2026-11-27. 2010-2025 from the BoJ's Past Monetary Policy Meetings page (boj.or.jp/en/mopo/mpmsche_minu/past.htm): decision date from each statement link (k<YYMMDD>), Outlook Report from its column. 2006-2009 and 2026 from the Statements on Monetary Policy year pages (state_<YEAR>), every statement link except reference documents. The two sources agree exactly over 2010-2025.
- 227 rows. Scheduled: 14 a year 2007-2015 (2006 from September; 8 a year from 2016; 2026 has 7, December being after the frozen end date). Unscheduled (11): coordinated US dollar funding actions 2008-09-18, 2008-09-29, 2008-10-14; extraordinary meetings 2008-12-02, 2009-12-01, 2010-05-10, 2010-08-30, 2011-11-30, 2020-05-22; meeting brought forward 2020-03-16. To verify against BoJ releases.
- info_meeting: Outlook Report released at the meeting (April and October to 2015, interim assessments in January and July not counted; January, April, July, October from 2016). For 2006-2009 and 2026 by the same month rule.
- Times: stated by the BoJ in statement titles for 139 meetings; 12:00 JST otherwise (roadmap 8.1: any Tokyo-daytime release falls inside the option window).
- Year pages write dates with &nbsp; entities; decoded before parsing.

## Combined calendar, holidays and snapshot clock (src/calendars_combine.py)
- data/external/meetings.csv: 800 rows (FOMC 158 scheduled + 12 unscheduled; ECB 194 + 4; BoE 201 + 4; BoJ 217 + 10). announce_time_ny / announce_date_ny converted with zoneinfo: BoE 07:00 NY (08:00 in clock-change weeks), ECB 07:45 / 08:15 (08:45 / 09:15 in clock-change weeks), BoJ 22:00-23:00 NY on the previous day.
- Holidays (D6(f)): TARGET (holidays package, XECB) 120 days; England (GB, ENG) 180; Japan (JP) national holidays plus Tokyo bank holidays on 31 December, 2 and 3 January, 418 in total. The bank holidays are added because the Tokyo market is closed on them although they are not national holidays.
- data/external/london_snap_ny_time.csv: 18:00 London in New York time for each weekday; 13:00 normally, 14:00 on 280 clock-change weekdays, 17:00 on Fridays (roadmap 3.2).

## Time-convention test (src/friday_test.py, roadmap 9.6), run 2026-11-27
- Ordinary weeks: EURUSD 275, USDJPY 213, GBPUSD 256 (of 1,017). All 60 pair-years had at least 3.
- Ratio of mean Friday to mean Monday-Thursday London-close overnight vol: median 0.612 across pairs and years (IQR 0.587-0.642); by pair EURUSD 0.608, GBPUSD 0.611, USDJPY 0.627. 58 of 60 pair-years below 0.75; highest USDJPY 2014 (0.782) and 2008 (0.754); none at or above 0.85.
- DECISION (pre-registered rule): calendar-day convention (tau = 1/365) primary; business-day results reported alongside (D4).
- The ratio is slightly above the pure calendar-day value of 0.577 (sqrt(1/3)), consistent with some weekend variance. It does not support the Bloomberg help desk remark that Friday overnight vols are elevated relative to midweek.

## Event dataset (src/events.py, roadmap 10.2-10.3), built 2026-11-27
- One row per scheduled meeting per measured pair and source, 2007-06-01 to 2026-11-17: FOMC 155 per pair, ECB 186, BoE 192, BoJ 206 (London close).
- Window placement verified: every event's window is snapped on the decision date (FOMC) or the previous business day (ECB, BoE, BoJ), matching roadmap 3.5. 27 BoJ announcements fall after midnight New York (late Tokyo releases) and correctly use the previous business day's window.
- Exclusions, London close (D6): FOMC 8 at 12:30 and 24 in clock-change weeks per pair; overlaps BoE 110, ECB 95, FOMC 54 per pair, BoJ 31; weekend/holiday spans 2 each for BoE and BoJ; foreign holidays 2-5 for the FOMC; no missing data or insufficient baselines.
- Overlaps are mostly ECB-BoE same-Thursday meetings (63 shared windows, monthly cycles to 2015) and BoE announcements on the Thursday after a Wednesday FOMC (21). Reported separately as double events (D8).
- Eligible main sample (London close): 484 pair-events (FOMC 185 across three pairs, ECB 74, BoE 71, BoJ 154); holdout: FOMC 15, ECB 17, BoE 9, BoJ 19.

## Exploratory analysis (src/explore.py, roadmap 11), run 2026-11-27
- Main sample: 484 eligible pair-events, London close, calendar convention.
- Sanity checks (11.3): mean M above 1 for every bank-pair (1.68-2.62; medians 1.16-1.99); clean-day premium IV - RV positive for every pair (cal: EURUSD 985, USDJPY 1,290, GBPUSD 927 bp^2). Both pass.
- Figure 1: day-0 overnight vol / baseline vol 1.30 (BoJ), 1.31 (BoE), 1.36 (FOMC), 1.53 (ECB). Dips at days -3 and +2 (0.6-0.8) for FOMC, ECB and BoE are Friday windows (Wednesday-snapshot events), consistent with the Friday ratio of 0.61; the BoJ, meeting on varying weekdays, shows none.
- FOMC info_meeting bug fixed (2026-11-27): the 2007-2020 yearly pages link projections as SEP compilations (FOMC<date>SEPcompilation.pdf, SEPkey.pdf), which the calendar script did not recognize, so every 2007-2020 meeting was marked as not an information meeting. Found in Q3 (one FOMC information meeting per pair). After the fix: 4 projection meetings a year, except 2007 (1, projections began in October 2007), 2012 (5, transition from the January/April/June/November to the March/June/September/December schedule) and 2020 (3, March 2020 projections cancelled). The flag was not used before Q3; Phases 4-6 results are unchanged.
- Note: before April 2011 the FOMC's projections were released with the minutes, three weeks after the meeting, so 2007-2011 information meetings did not release projections within the event window.
