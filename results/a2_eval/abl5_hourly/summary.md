# A2 evaluation summary

Source: generator seed 73, split evaluation, days 0-4, demand scale 1.0
Configuration: planner=csp, tau=0.5, after_job=on-site, congested_multiplier=1.5, traffic_multipliers=Low=1,Medium=1.2,High=1.5, unobserved_traffic=initial, hmm_init=pi_is_t1, csp_node_limit=50, validate=yes, use_bayes=yes, use_hmm=yes; kernels=team, duty_rule=overtime, event_timing=tick, tick=15, day_end=43200, after_job=on-site
Command: python src/experiments/evaluate.py --seed 73 --split evaluation --days 5 --demand-scale 1.0 --after-job forecast --model data/models/forecast --csp-node-limit 50 --forecaster hourly --out outputs/a2_eval/abl5_hourly
Model: data/models/forecast (forecaster hourly, skill weight share); SHA-256 of the 6 files: 173e467796ac2877ec3a5cbf1f039ec5623157d615221ad47b1d7ce4787055ee
  32ccc7a7844641f29bddad6b4ffe64b2567ccad81c946c5298da3813bb9f3d6a  W1.npy
  a0beaf656bca91011ac044d618e3cdfd84d936c7abbea1d63ff5c8aa5b994f43  b1.npy
  6a4edf3458f56fe6fe7a3fcada046eb25e27113e79f10250d83ff8fc7de62c6a  W2.npy
  54a25a398ce17354b8b60784c9ca357d6dfeeee32289ecad71c814d9c5b6c264  b2.npy
  c3280165bf9f7a90552c2a856fdb6992de8a7337223e312f2200dcfb74c6205b  config.json
  d5ea13e6307ce30f412d5f21e24783d6ff96a222be95e8aa4cdc65fdf60a53f3  preprocessing.json

Days: 5

## Means over days

| metric | L-forecast |
|---|---|
| avg_response | 3190.205 |
| avg_response_1skill | 2611.478 |
| avg_response_2skill | 4006.046 |
| csp_nodes | 125288.400 |
| forecast_away | 227.200 |
| forecast_away_share | 0.645 |
| forecast_decisions | 352.200 |
| missed_by_class.Critical | 47.000 |
| missed_by_class.High | 72.800 |
| missed_by_class.Medium/Low | 159.000 |
| moves | 349.200 |
| n_handled | 362.800 |
| n_late | 227.400 |
| n_team_incidents | 38.400 |
| n_total | 414.200 |
| n_unhandled_by_reason.end of day | 51.400 |
| n_unhandled_by_reason.no capable responder | 0.000 |
| n_unhandled_by_reason.unreachable | 0.000 |
| overtime_max | 2919.219 |
| overtime_shifts | 64.400 |
| overtime_total | 77181.229 |
| pct_critical_met | 21.687 |
| pct_met | 32.928 |
| pct_met_1skill | 40.951 |
| pct_met_2skill | 21.467 |
| planner_calls | 2644.000 |
| responders_used | 30.000 |
| validation_errors | 0.000 |
| validation_warnings | 353.200 |
