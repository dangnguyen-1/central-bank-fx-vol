# Data dictionary: data/processed/events.parquet

One row per scheduled meeting per measured pair and source. Measures exist under both conventions (suffix _cal for 1/365, primary; _bus for 1/252).

| Column | Meaning |
|---|---|
| bank | FOMC, ECB, BoJ or BoE |
| pair | EURUSD, USDJPY or GBPUSD |
| source | bgnl (London close, primary) or bgn (New York close, R1) |
| decision_date | meeting decision date (local) |
| announce_time_ny | announcement time, New York |
| announce_date_ny |  |
| info_meeting | projections / report meeting (roadmap 8.1) |
| press_conference | press conference held |
| period | P1-P4 or Holdout (roadmap 13.2) |
| year |  |
| holdout | decision date on or after 2024-01-01 (D12) |
| fomc_1230 |  |
| fomc_clock_change |  |
| no_window |  |
| overlap |  |
| overlap_with | other banks with a scheduled meeting in the window |
| weekend_or_holiday_span |  |
| foreign_holiday |  |
| snap_date | snapshot date of the window capturing the announcement |
| snap_time_ny |  |
| expiry_date |  |
| tau_days | calendar days snapshot to expiry |
| tau_cal |  |
| tau_bus |  |
| sigma_mid | overnight mid vol, decimal |
| sigma_bid |  |
| sigma_ask |  |
| sigma_1w |  |
| sigma_2w |  |
| sigma_1m |  |
| S0 | spot at snapshot |
| ST | BFIX at expiry |
| R | ln(ST/S0) |
| RV | R squared |
| IV_cal | sigma_mid^2 x tau_days/365 |
| IV_bus | sigma_mid^2 / 252 |
| straddle_mid_cal |  |
| straddle_bid_cal |  |
| straddle_mid_bus |  |
| straddle_bid_bus |  |
| payoff |  |
| events_in_window |  |
| us_release_in_window |  |
| us_releases |  |
| unscheduled_in_window |  |
| n_baseline | clean days in B(e) |
| missing_data |  |
| insufficient_baseline |  |
| base_RV | mean RV over B(e) |
| base_IV_cal | mean IV over B(e) |
| M_cal | event multiple IV / base_IV |
| EIV_cal | implied event variance |
| implied_event_move_cal |  |
| ERV_cal | realized event variance |
| EP_cal | event premium EIV - ERV |
| EP_norm_cal | EP / base_IV (ordinary days of variance) |
| pnl_short_bid_cal_bp | S1 P&L, bp of notional |
| cost_drag_cal_bp | mid minus bid straddle, bp |
| base_IV_bus | mean IV over B(e) |
| M_bus | event multiple IV / base_IV |
| EIV_bus | implied event variance |
| implied_event_move_bus |  |
| ERV_bus | realized event variance |
| EP_bus | event premium EIV - ERV |
| EP_norm_bus | EP / base_IV (ordinary days of variance) |
| pnl_short_bid_bus_bp | S1 P&L, bp of notional |
| cost_drag_bus_bp | mid minus bid straddle, bp |
| exclusion_reason | first D6 exclusion that applies, blank if eligible |
| eligible | no exclusion |
