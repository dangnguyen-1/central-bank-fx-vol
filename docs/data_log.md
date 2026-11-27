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
