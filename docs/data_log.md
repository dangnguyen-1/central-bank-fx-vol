# Data log

## Bloomberg data
- Source: Bloomberg Terminal, pulled by the author; stored as data/raw/FX_Vol_Dataset.xlsx (not committed; Bloomberg data cannot be redistributed).
- 5 tabs, 33 tickers (90 series): IV NY (12 vol tickers, BGN), IV LDN (12, BGNL), Spot NY close (3, BGN, PX_LAST/OPEN/HIGH/LOW), Spot LDN close (3, BGNL), BFIX 10AM NY (3, F100). Each ticker is a block of columns: date, then its fields.
- Date range: 2006-09-01 to 2026-11-17 (frozen end date, D1). Vol and spot: 5,273 weekday rows each, no gaps or duplicate dates. BFIX: one row per calendar day from 2006-09-01, values from 2007-02-28.
- Non-trading days: BFIX pulled with calendar days and Bloomberg's default fill (previous value), so weekends and holidays repeat the last fixing (e.g. EUR F100 on 2019-12-25 equals 2019-12-24). Vol and spot carry genuine thin quotes on holidays such as 25 December and 1 January (not copies of the previous day). Handled as in D3 and D6.
- Snapshot-time records (TRADING_DAY_END_TIME_EOD) and DES screenshots: [to be added, or stated as a limitation].
