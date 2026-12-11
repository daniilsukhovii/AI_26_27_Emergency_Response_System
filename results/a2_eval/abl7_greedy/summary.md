# A2 evaluation summary

Source: generator seed 73, split evaluation, days 0-9, demand scale 1.0
Configuration: planner=greedy, tau=0.5, after_job=on-site, congested_multiplier=1.5, traffic_multipliers=Low=1,Medium=1.2,High=1.5, unobserved_traffic=initial, hmm_init=pi_is_t1, csp_node_limit=200000, validate=yes, use_bayes=yes, use_hmm=yes; kernels=team, duty_rule=overtime, event_timing=tick, tick=15, day_end=43200, after_job=on-site
Command: python src/experiments/evaluate.py --seed 73 --split evaluation --days 10 --demand-scale 1.0 --after-job on-site return forecast --model data/models/forecast --planner greedy --out outputs/a2_eval/abl7_greedy
Model: data/models/forecast (forecaster mlp, skill weight share); SHA-256 of the 6 files: 173e467796ac2877ec3a5cbf1f039ec5623157d615221ad47b1d7ce4787055ee
  32ccc7a7844641f29bddad6b4ffe64b2567ccad81c946c5298da3813bb9f3d6a  W1.npy
  a0beaf656bca91011ac044d618e3cdfd84d936c7abbea1d63ff5c8aa5b994f43  b1.npy
  6a4edf3458f56fe6fe7a3fcada046eb25e27113e79f10250d83ff8fc7de62c6a  W2.npy
  54a25a398ce17354b8b60784c9ca357d6dfeeee32289ecad71c814d9c5b6c264  b2.npy
  c3280165bf9f7a90552c2a856fdb6992de8a7337223e312f2200dcfb74c6205b  config.json
  d5ea13e6307ce30f412d5f21e24783d6ff96a222be95e8aa4cdc65fdf60a53f3  preprocessing.json

Days: 10

## Means over days

| metric | B-onsite | B-return | L-forecast |
|---|---|---|---|
| avg_response | 1994.136 | 3279.098 | 2794.396 |
| avg_response_1skill | 1859.978 | 3167.784 | 2596.050 |
| avg_response_2skill | 2189.469 | 3458.509 | 3100.411 |
| csp_nodes | 0.000 | 0.000 | 0.000 |
| forecast_away | n/a | n/a | 229.000 |
| forecast_away_share | n/a | n/a | 0.646 |
| forecast_decisions | n/a | n/a | 354.800 |
| missed_by_class.Critical | 44.300 | 49.000 | 46.500 |
| missed_by_class.High | 62.900 | 82.800 | 72.700 |
| missed_by_class.Medium/Low | 118.800 | 166.900 | 150.100 |
| moves | 0.000 | 333.900 | 350.100 |
| n_handled | 393.900 | 361.800 | 373.900 |
| n_late | 217.600 | 258.200 | 240.900 |
| n_team_incidents | 43.200 | 21.700 | 28.900 |
| n_total | 402.300 | 402.300 | 402.300 |
| n_unhandled_by_reason.end of day | 8.400 | 40.500 | 28.400 |
| n_unhandled_by_reason.no capable responder | 0.000 | 0.000 | 0.000 |
| n_unhandled_by_reason.unreachable | 0.000 | 0.000 | 0.000 |
| overtime_max | 2903.791 | 3021.383 | 2873.977 |
| overtime_shifts | 68.400 | 61.200 | 64.700 |
| overtime_total | 76317.646 | 68949.842 | 71813.881 |
| pct_critical_met | 23.564 | 14.989 | 19.545 |
| pct_met | 44.082 | 25.962 | 33.249 |
| pct_met_1skill | 52.945 | 32.395 | 41.493 |
| pct_met_2skill | 31.002 | 16.497 | 21.048 |
| planner_calls | 2955.800 | 2318.300 | 2559.300 |
| responders_used | 30.000 | 30.000 | 30.000 |
| validation_errors | 0.000 | 0.000 | 0.000 |
| validation_warnings | 294.400 | 359.900 | 336.900 |

## Paired differences: B-return − B-onsite (per day)

| metric | n | mean | sd | 95 % CI | days better |
|---|---|---|---|---|---|
| avg_response | 10 | 1284.962 | 209.086 | [1135.390, 1434.533] | 0 |
| avg_response_1skill | 10 | 1307.806 | 256.035 | [1124.649, 1490.962] | 0 |
| avg_response_2skill | 10 | 1269.040 | 261.809 | [1081.753, 1456.327] | 0 |
| csp_nodes | 10 | 0.000 | 0.000 | [0.000, 0.000] | - |
| forecast_away | 0 | n/a | n/a | n/a | - |
| forecast_away_share | 0 | n/a | n/a | n/a | - |
| forecast_decisions | 0 | n/a | n/a | n/a | - |
| missed_by_class.Critical | 10 | 4.700 | 3.561 | [2.153, 7.247] | 1 |
| missed_by_class.High | 10 | 19.900 | 6.806 | [15.031, 24.769] | 0 |
| missed_by_class.Medium/Low | 10 | 48.100 | 13.956 | [38.117, 58.083] | 0 |
| moves | 10 | 333.900 | 9.769 | [326.912, 340.888] | - |
| n_handled | 10 | -32.100 | 14.449 | [-42.436, -21.764] | 0 |
| n_late | 10 | 40.600 | 24.722 | [22.915, 58.285] | 1 |
| n_team_incidents | 10 | -21.500 | 7.792 | [-27.074, -15.926] | - |
| n_total | 10 | 0.000 | 0.000 | [0.000, 0.000] | - |
| n_unhandled_by_reason.end of day | 10 | 32.100 | 14.449 | [21.764, 42.436] | 0 |
| n_unhandled_by_reason.no capable responder | 10 | 0.000 | 0.000 | [0.000, 0.000] | 0 |
| n_unhandled_by_reason.unreachable | 10 | 0.000 | 0.000 | [0.000, 0.000] | 0 |
| overtime_max | 10 | 117.592 | 304.059 | [-99.919, 335.103] | 5 |
| overtime_shifts | 10 | -7.200 | 1.874 | [-8.540, -5.860] | 10 |
| overtime_total | 10 | -7367.804 | 9811.437 | [-14386.483, -349.125] | 8 |
| pct_critical_met | 10 | -8.575 | 6.552 | [-13.262, -3.888] | 1 |
| pct_met | 10 | -18.120 | 4.705 | [-21.486, -14.755] | 0 |
| pct_met_1skill | 10 | -20.550 | 5.933 | [-24.794, -16.306] | 0 |
| pct_met_2skill | 10 | -14.504 | 4.180 | [-17.495, -11.514] | 0 |
| planner_calls | 10 | -637.500 | 229.921 | [-801.976, -473.024] | - |
| responders_used | 10 | 0.000 | 0.000 | [0.000, 0.000] | - |
| validation_errors | 10 | 0.000 | 0.000 | [0.000, 0.000] | - |
| validation_warnings | 10 | 65.500 | 19.682 | [51.420, 79.580] | - |

## Paired differences: L-forecast − B-onsite (per day)

| metric | n | mean | sd | 95 % CI | days better |
|---|---|---|---|---|---|
| avg_response | 10 | 800.260 | 211.611 | [648.883, 951.638] | 0 |
| avg_response_1skill | 10 | 736.072 | 338.573 | [493.872, 978.272] | 0 |
| avg_response_2skill | 10 | 910.942 | 287.949 | [704.956, 1116.928] | 0 |
| csp_nodes | 10 | 0.000 | 0.000 | [0.000, 0.000] | - |
| forecast_away | 0 | n/a | n/a | n/a | - |
| forecast_away_share | 0 | n/a | n/a | n/a | - |
| forecast_decisions | 0 | n/a | n/a | n/a | - |
| missed_by_class.Critical | 10 | 2.200 | 3.490 | [-0.296, 4.696] | 1 |
| missed_by_class.High | 10 | 9.800 | 6.957 | [4.823, 14.777] | 1 |
| missed_by_class.Medium/Low | 10 | 31.300 | 7.818 | [25.707, 36.893] | 0 |
| moves | 10 | 350.100 | 11.200 | [342.088, 358.112] | - |
| n_handled | 10 | -20.000 | 10.132 | [-27.248, -12.752] | 0 |
| n_late | 10 | 23.300 | 17.645 | [10.678, 35.922] | 1 |
| n_team_incidents | 10 | -14.300 | 8.111 | [-20.102, -8.498] | - |
| n_total | 10 | 0.000 | 0.000 | [0.000, 0.000] | - |
| n_unhandled_by_reason.end of day | 10 | 20.000 | 10.132 | [12.752, 27.248] | 0 |
| n_unhandled_by_reason.no capable responder | 10 | 0.000 | 0.000 | [0.000, 0.000] | 0 |
| n_unhandled_by_reason.unreachable | 10 | 0.000 | 0.000 | [0.000, 0.000] | 0 |
| overtime_max | 10 | -29.813 | 442.841 | [-346.603, 286.976] | 7 |
| overtime_shifts | 10 | -3.700 | 1.418 | [-4.714, -2.686] | 10 |
| overtime_total | 10 | -4503.765 | 6610.021 | [-9232.289, 224.759] | 7 |
| pct_critical_met | 10 | -4.019 | 5.926 | [-8.259, 0.220] | 1 |
| pct_met | 10 | -10.833 | 3.019 | [-12.992, -8.673] | 0 |
| pct_met_1skill | 10 | -11.452 | 2.962 | [-13.571, -9.333] | 0 |
| pct_met_2skill | 10 | -9.954 | 3.889 | [-12.735, -7.172] | 0 |
| planner_calls | 10 | -396.500 | 197.951 | [-538.106, -254.894] | - |
| responders_used | 10 | 0.000 | 0.000 | [0.000, 0.000] | - |
| validation_errors | 10 | 0.000 | 0.000 | [0.000, 0.000] | - |
| validation_warnings | 10 | 42.500 | 11.702 | [34.129, 50.871] | - |
