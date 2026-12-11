# A2 evaluation summary

Source: CSV replay of data/generated/s73_eval_x1.0, split evaluation
Configuration: planner=csp, tau=0.5, after_job=on-site, congested_multiplier=1.5, traffic_multipliers=Low=1,Medium=1.2,High=1.5, unobserved_traffic=initial, hmm_init=pi_is_t1, csp_node_limit=50, validate=yes, use_bayes=yes, use_hmm=yes; kernels=team, duty_rule=overtime, event_timing=incident, tick=15, day_end=43200, after_job=on-site
Command: python src/experiments/evaluate.py --source csv --days-dir data/generated/s73_eval_x1.0 --days 5 --after-job forecast --model data/models/forecast --event-timing incident --csp-node-limit 50 --out outputs/a2_eval/abl1_timing
Model: data/models/forecast (forecaster mlp, skill weight share); SHA-256 of the 6 files: 173e467796ac2877ec3a5cbf1f039ec5623157d615221ad47b1d7ce4787055ee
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
| avg_response | 3041.171 |
| avg_response_1skill | 2471.325 |
| avg_response_2skill | 3849.887 |
| csp_nodes | 34238.600 |
| forecast_away | 230.800 |
| forecast_away_share | 0.646 |
| forecast_decisions | 357.400 |
| missed_by_class.Critical | 45.600 |
| missed_by_class.High | 72.000 |
| missed_by_class.Medium/Low | 149.200 |
| moves | 353.000 |
| n_handled | 368.200 |
| n_late | 220.800 |
| n_team_incidents | 39.200 |
| n_total | 414.200 |
| n_unhandled_by_reason.end of day | 46.000 |
| n_unhandled_by_reason.no capable responder | 0.000 |
| n_unhandled_by_reason.unreachable | 0.000 |
| overtime_max | 2979.540 |
| overtime_shifts | 65.600 |
| overtime_total | 74628.759 |
| pct_critical_met | 23.469 |
| pct_met | 35.903 |
| pct_met_1skill | 44.344 |
| pct_met_2skill | 23.791 |
| planner_calls | 727.200 |
| responders_used | 30.000 |
| validation_errors | 0.000 |
| validation_warnings | 340.800 |
