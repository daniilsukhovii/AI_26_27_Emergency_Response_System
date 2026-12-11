# A2 evaluation summary

Source: generator seed 73, split evaluation, days 0-9, demand scale 1.0
Configuration: planner=csp, tau=0.5, after_job=on-site, congested_multiplier=1.5, traffic_multipliers=Low=1,Medium=1.2,High=1.5, unobserved_traffic=initial, hmm_init=pi_is_t1, csp_node_limit=50, validate=yes, use_bayes=yes, use_hmm=yes; kernels=team, duty_rule=overtime, event_timing=tick, tick=15, day_end=43200, after_job=on-site
Command: python src/experiments/evaluate.py --seed 73 --split evaluation --days 10 --demand-scale 1.0 --after-job forecast --model data/models/forecast --csp-node-limit 50 --baseline results/a2_baseline/baseline_x1.0 --out outputs/a2_eval/x1.0
Model: data/models/forecast (forecaster mlp, skill weight share); SHA-256 of the 6 files: 173e467796ac2877ec3a5cbf1f039ec5623157d615221ad47b1d7ce4787055ee
  32ccc7a7844641f29bddad6b4ffe64b2567ccad81c946c5298da3813bb9f3d6a  W1.npy
  a0beaf656bca91011ac044d618e3cdfd84d936c7abbea1d63ff5c8aa5b994f43  b1.npy
  6a4edf3458f56fe6fe7a3fcada046eb25e27113e79f10250d83ff8fc7de62c6a  W2.npy
  54a25a398ce17354b8b60784c9ca357d6dfeeee32289ecad71c814d9c5b6c264  b2.npy
  c3280165bf9f7a90552c2a856fdb6992de8a7337223e312f2200dcfb74c6205b  config.json
  d5ea13e6307ce30f412d5f21e24783d6ff96a222be95e8aa4cdc65fdf60a53f3  preprocessing.json
Baseline: results/a2_baseline/baseline_x1.0 (per_day.csv rows of B-onsite, B-return, D-27)

Days: 10

## Means over days

| metric | B-onsite | B-return | L-forecast |
|---|---|---|---|
| avg_response | 1787.234 | 3184.883 | 2820.343 |
| avg_response_1skill | 1373.146 | 2571.689 | 2123.330 |
| avg_response_2skill | 2387.659 | 4089.875 | 3852.120 |
| csp_nodes | 134810.400 | 123797.100 | 128484.700 |
| forecast_away | n/a | n/a | 226.300 |
| forecast_away_share | n/a | n/a | 0.637 |
| forecast_decisions | n/a | n/a | 354.900 |
| missed_by_class.Critical | 38.500 | 48.200 | 45.000 |
| missed_by_class.High | 50.200 | 72.800 | 62.900 |
| missed_by_class.Medium/Low | 93.900 | 153.400 | 137.800 |
| moves | 0.000 | 339.000 | 350.400 |
| n_handled | 395.600 | 357.500 | 366.700 |
| n_late | 175.900 | 229.600 | 210.100 |
| n_team_incidents | 45.700 | 35.000 | 36.600 |
| n_total | 402.300 | 402.300 | 402.300 |
| n_unhandled_by_reason.end of day | 6.700 | 44.800 | 35.600 |
| n_unhandled_by_reason.no capable responder | 0.000 | 0.000 | 0.000 |
| n_unhandled_by_reason.unreachable | 0.000 | 0.000 | 0.000 |
| overtime_max | 2900.655 | 2821.538 | 3085.410 |
| overtime_shifts | 68.200 | 61.100 | 65.800 |
| overtime_total | 73534.645 | 69685.432 | 76122.753 |
| pct_critical_met | 33.747 | 16.508 | 22.236 |
| pct_met | 54.812 | 32.105 | 39.099 |
| pct_met_1skill | 65.496 | 39.477 | 48.360 |
| pct_met_2skill | 39.122 | 21.230 | 25.438 |
| planner_calls | 3019.800 | 2600.700 | 2722.900 |
| responders_used | 29.900 | 30.000 | 30.000 |
| validation_errors | 0.000 | 0.000 | 0.000 |
| validation_warnings | 256.000 | 341.100 | 320.300 |

## Paired differences: B-return − B-onsite (per day)

| metric | n | mean | sd | 95 % CI | days better |
|---|---|---|---|---|---|
| avg_response | 10 | 1397.649 | 357.605 | [1141.834, 1653.465] | 0 |
| avg_response_1skill | 10 | 1198.542 | 555.415 | [801.222, 1595.863] | 0 |
| avg_response_2skill | 10 | 1702.217 | 497.915 | [1346.030, 2058.404] | 0 |
| csp_nodes | 10 | -11013.300 | 14442.713 | [-21344.995, -681.605] | - |
| forecast_away | 0 | n/a | n/a | n/a | - |
| forecast_away_share | 0 | n/a | n/a | n/a | - |
| forecast_decisions | 0 | n/a | n/a | n/a | - |
| missed_by_class.Critical | 10 | 9.700 | 2.003 | [8.267, 11.133] | 0 |
| missed_by_class.High | 10 | 22.600 | 4.789 | [19.174, 26.026] | 0 |
| missed_by_class.Medium/Low | 10 | 59.500 | 15.953 | [48.088, 70.912] | 0 |
| moves | 10 | 339.000 | 7.944 | [333.317, 344.683] | - |
| n_handled | 10 | -38.100 | 17.717 | [-50.774, -25.426] | 0 |
| n_late | 10 | 53.700 | 14.469 | [43.350, 64.050] | 0 |
| n_team_incidents | 10 | -10.700 | 5.870 | [-14.899, -6.501] | - |
| n_total | 10 | 0.000 | 0.000 | [0.000, 0.000] | - |
| n_unhandled_by_reason.end of day | 10 | 38.100 | 17.717 | [25.426, 50.774] | 0 |
| n_unhandled_by_reason.no capable responder | 10 | 0.000 | 0.000 | [0.000, 0.000] | 0 |
| n_unhandled_by_reason.unreachable | 10 | 0.000 | 0.000 | [0.000, 0.000] | 0 |
| overtime_max | 10 | -79.117 | 398.558 | [-364.228, 205.994] | 6 |
| overtime_shifts | 10 | -7.100 | 1.729 | [-8.337, -5.863] | 10 |
| overtime_total | 10 | -3849.213 | 5248.970 | [-7604.100, -94.326] | 7 |
| pct_critical_met | 10 | -17.239 | 4.957 | [-20.785, -13.693] | 0 |
| pct_met | 10 | -22.707 | 3.618 | [-25.296, -20.119] | 0 |
| pct_met_1skill | 10 | -26.019 | 3.773 | [-28.718, -23.320] | 0 |
| pct_met_2skill | 10 | -17.892 | 4.447 | [-21.073, -14.711] | 0 |
| planner_calls | 10 | -419.100 | 218.760 | [-575.591, -262.609] | - |
| responders_used | 10 | 0.100 | 0.316 | [-0.126, 0.326] | - |
| validation_errors | 10 | 0.000 | 0.000 | [0.000, 0.000] | - |
| validation_warnings | 10 | 85.100 | 18.089 | [72.160, 98.040] | - |

## Paired differences: L-forecast − B-onsite (per day)

| metric | n | mean | sd | 95 % CI | days better |
|---|---|---|---|---|---|
| avg_response | 10 | 1033.109 | 266.009 | [842.818, 1223.401] | 0 |
| avg_response_1skill | 10 | 750.184 | 366.003 | [488.361, 1012.007] | 0 |
| avg_response_2skill | 10 | 1464.461 | 596.105 | [1038.033, 1890.889] | 0 |
| csp_nodes | 10 | -6325.700 | 13621.920 | [-16070.234, 3418.834] | - |
| forecast_away | 0 | n/a | n/a | n/a | - |
| forecast_away_share | 0 | n/a | n/a | n/a | - |
| forecast_decisions | 0 | n/a | n/a | n/a | - |
| missed_by_class.Critical | 10 | 6.500 | 3.308 | [4.133, 8.867] | 0 |
| missed_by_class.High | 10 | 12.700 | 6.395 | [8.125, 17.275] | 0 |
| missed_by_class.Medium/Low | 10 | 43.900 | 11.571 | [35.623, 52.177] | 0 |
| moves | 10 | 350.400 | 12.204 | [341.670, 359.130] | - |
| n_handled | 10 | -28.900 | 10.989 | [-36.761, -21.039] | 0 |
| n_late | 10 | 34.200 | 16.679 | [22.269, 46.131] | 0 |
| n_team_incidents | 10 | -9.100 | 4.748 | [-12.497, -5.703] | - |
| n_total | 10 | 0.000 | 0.000 | [0.000, 0.000] | - |
| n_unhandled_by_reason.end of day | 10 | 28.900 | 10.989 | [21.039, 36.761] | 0 |
| n_unhandled_by_reason.no capable responder | 10 | 0.000 | 0.000 | [0.000, 0.000] | 0 |
| n_unhandled_by_reason.unreachable | 10 | 0.000 | 0.000 | [0.000, 0.000] | 0 |
| overtime_max | 10 | 184.755 | 378.270 | [-85.843, 455.353] | 3 |
| overtime_shifts | 10 | -2.400 | 1.955 | [-3.799, -1.001] | 8 |
| overtime_total | 10 | 2588.108 | 6403.522 | [-1992.696, 7168.912] | 3 |
| pct_critical_met | 10 | -11.510 | 6.645 | [-16.264, -6.757] | 0 |
| pct_met | 10 | -15.713 | 3.628 | [-18.309, -13.118] | 0 |
| pct_met_1skill | 10 | -17.136 | 4.444 | [-20.316, -13.957] | 0 |
| pct_met_2skill | 10 | -13.684 | 3.988 | [-16.537, -10.832] | 0 |
| planner_calls | 10 | -296.900 | 196.420 | [-437.410, -156.390] | - |
| responders_used | 10 | 0.100 | 0.316 | [-0.126, 0.326] | - |
| validation_errors | 10 | 0.000 | 0.000 | [0.000, 0.000] | - |
| validation_warnings | 10 | 64.300 | 13.776 | [54.445, 74.155] | - |

## Paired differences: L-forecast − B-return (per day)

| metric | n | mean | sd | 95 % CI | days better |
|---|---|---|---|---|---|
| avg_response | 10 | -364.540 | 238.161 | [-534.911, -194.170] | 10 |
| avg_response_1skill | 10 | -448.359 | 255.462 | [-631.105, -265.612] | 10 |
| avg_response_2skill | 10 | -237.756 | 344.399 | [-484.124, 8.612] | 7 |
| csp_nodes | 10 | 4687.600 | 8627.200 | [-1483.927, 10859.127] | - |
| forecast_away | 0 | n/a | n/a | n/a | - |
| forecast_away_share | 0 | n/a | n/a | n/a | - |
| forecast_decisions | 0 | n/a | n/a | n/a | - |
| missed_by_class.Critical | 10 | -3.200 | 2.658 | [-5.102, -1.298] | 8 |
| missed_by_class.High | 10 | -9.900 | 8.837 | [-16.222, -3.578] | 9 |
| missed_by_class.Medium/Low | 10 | -15.600 | 10.265 | [-22.943, -8.257] | 9 |
| moves | 10 | 11.400 | 5.602 | [7.393, 15.407] | - |
| n_handled | 10 | 9.200 | 8.162 | [3.361, 15.039] | 9 |
| n_late | 10 | -19.500 | 11.731 | [-27.892, -11.108] | 9 |
| n_team_incidents | 10 | 1.600 | 5.358 | [-2.233, 5.433] | - |
| n_total | 10 | 0.000 | 0.000 | [0.000, 0.000] | - |
| n_unhandled_by_reason.end of day | 10 | -9.200 | 8.162 | [-15.039, -3.361] | 9 |
| n_unhandled_by_reason.no capable responder | 10 | 0.000 | 0.000 | [0.000, 0.000] | 0 |
| n_unhandled_by_reason.unreachable | 10 | 0.000 | 0.000 | [0.000, 0.000] | 0 |
| overtime_max | 10 | 263.872 | 247.961 | [86.491, 441.253] | 1 |
| overtime_shifts | 10 | 4.700 | 2.497 | [2.914, 6.486] | 0 |
| overtime_total | 10 | 6437.321 | 5922.105 | [2200.903, 10673.740] | 2 |
| pct_critical_met | 10 | 5.728 | 4.856 | [2.254, 9.202] | 8 |
| pct_met | 10 | 6.994 | 3.600 | [4.419, 9.569] | 9 |
| pct_met_1skill | 10 | 8.882 | 4.546 | [5.630, 12.135] | 9 |
| pct_met_2skill | 10 | 4.208 | 3.678 | [1.577, 6.839] | 9 |
| planner_calls | 10 | 122.200 | 176.008 | [-3.709, 248.109] | - |
| responders_used | 10 | 0.000 | 0.000 | [0.000, 0.000] | - |
| validation_errors | 10 | 0.000 | 0.000 | [0.000, 0.000] | - |
| validation_warnings | 10 | -20.800 | 16.151 | [-32.354, -9.246] | - |

## After-job stations of L-forecast

Decisions to a station other than the responder's own base: 2263 of 3549 (63.8 %)
