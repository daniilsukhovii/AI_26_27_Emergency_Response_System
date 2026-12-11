# A2 evaluation summary

Source: generator seed 73, split evaluation, days 0-4, demand scale 1.3
Configuration: planner=csp, tau=0.5, after_job=on-site, congested_multiplier=1.5, traffic_multipliers=Low=1,Medium=1.2,High=1.5, unobserved_traffic=initial, hmm_init=pi_is_t1, csp_node_limit=50, validate=yes, use_bayes=yes, use_hmm=yes; kernels=team, duty_rule=overtime, event_timing=tick, tick=15, day_end=43200, after_job=on-site
Command: python src/experiments/evaluate.py --seed 73 --split evaluation --days 5 --demand-scale 1.3 --after-job forecast --model data/models/forecast --csp-node-limit 50 --baseline results/a2_baseline/baseline_x1.3 --out outputs/a2_eval/x1.3
Model: data/models/forecast (forecaster mlp, skill weight share); SHA-256 of the 6 files: 173e467796ac2877ec3a5cbf1f039ec5623157d615221ad47b1d7ce4787055ee
  32ccc7a7844641f29bddad6b4ffe64b2567ccad81c946c5298da3813bb9f3d6a  W1.npy
  a0beaf656bca91011ac044d618e3cdfd84d936c7abbea1d63ff5c8aa5b994f43  b1.npy
  6a4edf3458f56fe6fe7a3fcada046eb25e27113e79f10250d83ff8fc7de62c6a  W2.npy
  54a25a398ce17354b8b60784c9ca357d6dfeeee32289ecad71c814d9c5b6c264  b2.npy
  c3280165bf9f7a90552c2a856fdb6992de8a7337223e312f2200dcfb74c6205b  config.json
  d5ea13e6307ce30f412d5f21e24783d6ff96a222be95e8aa4cdc65fdf60a53f3  preprocessing.json
Baseline: results/a2_baseline/baseline_x1.3 (per_day.csv rows of B-onsite, B-return, D-27)

Days: 5

## Means over days

| metric | B-onsite | B-return | L-forecast |
|---|---|---|---|
| avg_response | 3120.234 | 4641.288 | 4287.862 |
| avg_response_1skill | 2821.214 | 4587.357 | 4082.773 |
| avg_response_2skill | 3538.071 | 4696.311 | 4574.221 |
| csp_nodes | 129975.600 | 120920.600 | 124154.800 |
| forecast_away | n/a | n/a | 247.400 |
| forecast_away_share | n/a | n/a | 0.647 |
| forecast_decisions | n/a | n/a | 382.200 |
| missed_by_class.Critical | 54.400 | 59.800 | 57.200 |
| missed_by_class.High | 83.000 | 111.600 | 98.400 |
| missed_by_class.Medium/Low | 219.800 | 259.600 | 257.200 |
| moves | 0.000 | 366.600 | 380.000 |
| n_handled | 458.800 | 370.600 | 386.800 |
| n_late | 289.400 | 275.000 | 273.000 |
| n_team_incidents | 57.400 | 48.200 | 44.800 |
| n_total | 526.600 | 526.600 | 526.600 |
| n_unhandled_by_reason.end of day | 67.800 | 156.000 | 139.800 |
| n_unhandled_by_reason.no capable responder | 0.000 | 0.000 | 0.000 |
| n_unhandled_by_reason.unreachable | 0.000 | 0.000 | 0.000 |
| overtime_max | 2917.408 | 2923.578 | 2683.188 |
| overtime_shifts | 69.200 | 63.800 | 66.400 |
| overtime_total | 86423.735 | 72702.528 | 75823.468 |
| pct_critical_met | 25.711 | 18.418 | 21.830 |
| pct_met | 32.684 | 18.584 | 22.000 |
| pct_met_1skill | 38.021 | 21.660 | 25.737 |
| pct_met_2skill | 24.836 | 13.919 | 16.392 |
| planner_calls | 2752.000 | 2620.600 | 2632.600 |
| responders_used | 30.000 | 30.000 | 30.000 |
| validation_errors | 0.000 | 0.000 | 0.000 |
| validation_warnings | 439.000 | 506.800 | 494.000 |

## Paired differences: B-return − B-onsite (per day)

| metric | n | mean | sd | 95 % CI | days better |
|---|---|---|---|---|---|
| avg_response | 5 | 1521.054 | 414.182 | [1006.779, 2035.329] | 0 |
| avg_response_1skill | 5 | 1766.143 | 779.511 | [798.251, 2734.034] | 0 |
| avg_response_2skill | 5 | 1158.240 | 535.050 | [493.887, 1822.592] | 0 |
| csp_nodes | 5 | -9055.000 | 10393.293 | [-21959.978, 3849.978] | - |
| forecast_away | 0 | n/a | n/a | n/a | - |
| forecast_away_share | 0 | n/a | n/a | n/a | - |
| forecast_decisions | 0 | n/a | n/a | n/a | - |
| missed_by_class.Critical | 5 | 5.400 | 4.037 | [0.387, 10.413] | 1 |
| missed_by_class.High | 5 | 28.600 | 11.327 | [14.536, 42.664] | 0 |
| missed_by_class.Medium/Low | 5 | 39.800 | 14.429 | [21.884, 57.716] | 0 |
| moves | 5 | 366.600 | 13.088 | [350.349, 382.851] | - |
| n_handled | 5 | -88.200 | 17.225 | [-109.588, -66.812] | 0 |
| n_late | 5 | -14.400 | 16.935 | [-35.428, 6.628] | 4 |
| n_team_incidents | 5 | -9.200 | 6.301 | [-17.023, -1.377] | - |
| n_total | 5 | 0.000 | 0.000 | [0.000, 0.000] | - |
| n_unhandled_by_reason.end of day | 5 | 88.200 | 17.225 | [66.812, 109.588] | 0 |
| n_unhandled_by_reason.no capable responder | 5 | 0.000 | 0.000 | [0.000, 0.000] | 0 |
| n_unhandled_by_reason.unreachable | 5 | 0.000 | 0.000 | [0.000, 0.000] | 0 |
| overtime_max | 5 | 6.170 | 464.570 | [-570.669, 583.010] | 3 |
| overtime_shifts | 5 | -5.400 | 1.817 | [-7.656, -3.144] | 5 |
| overtime_total | 5 | -13721.207 | 9286.661 | [-25252.120, -2190.294] | 5 |
| pct_critical_met | 5 | -7.293 | 5.219 | [-13.773, -0.813] | 1 |
| pct_met | 5 | -14.100 | 3.804 | [-18.822, -9.377] | 0 |
| pct_met_1skill | 5 | -16.362 | 5.823 | [-23.591, -9.132] | 0 |
| pct_met_2skill | 5 | -10.916 | 3.524 | [-15.292, -6.541] | 0 |
| planner_calls | 5 | -131.400 | 187.050 | [-363.654, 100.854] | - |
| responders_used | 5 | 0.000 | 0.000 | [0.000, 0.000] | - |
| validation_errors | 5 | 0.000 | 0.000 | [0.000, 0.000] | - |
| validation_warnings | 5 | 67.800 | 18.674 | [44.614, 90.986] | - |

## Paired differences: L-forecast − B-onsite (per day)

| metric | n | mean | sd | 95 % CI | days better |
|---|---|---|---|---|---|
| avg_response | 5 | 1167.627 | 215.334 | [900.255, 1434.999] | 0 |
| avg_response_1skill | 5 | 1261.559 | 446.003 | [707.773, 1815.345] | 0 |
| avg_response_2skill | 5 | 1036.151 | 499.899 | [415.444, 1656.857] | 0 |
| csp_nodes | 5 | -5820.800 | 7247.036 | [-14819.184, 3177.584] | - |
| forecast_away | 0 | n/a | n/a | n/a | - |
| forecast_away_share | 0 | n/a | n/a | n/a | - |
| forecast_decisions | 0 | n/a | n/a | n/a | - |
| missed_by_class.Critical | 5 | 2.800 | 3.493 | [-1.537, 7.137] | 1 |
| missed_by_class.High | 5 | 15.400 | 13.315 | [-1.133, 31.933] | 1 |
| missed_by_class.Medium/Low | 5 | 37.400 | 10.807 | [23.981, 50.819] | 0 |
| moves | 5 | 380.000 | 12.767 | [364.147, 395.853] | - |
| n_handled | 5 | -72.000 | 17.277 | [-93.452, -50.548] | 0 |
| n_late | 5 | -16.400 | 19.705 | [-40.867, 8.067] | 4 |
| n_team_incidents | 5 | -12.600 | 8.961 | [-23.727, -1.473] | - |
| n_total | 5 | 0.000 | 0.000 | [0.000, 0.000] | - |
| n_unhandled_by_reason.end of day | 5 | 72.000 | 17.277 | [50.548, 93.452] | 0 |
| n_unhandled_by_reason.no capable responder | 5 | 0.000 | 0.000 | [0.000, 0.000] | 0 |
| n_unhandled_by_reason.unreachable | 5 | 0.000 | 0.000 | [0.000, 0.000] | 0 |
| overtime_max | 5 | -234.219 | 305.360 | [-613.374, 144.935] | 3 |
| overtime_shifts | 5 | -2.800 | 0.837 | [-3.839, -1.761] | 5 |
| overtime_total | 5 | -10600.267 | 6508.017 | [-18681.037, -2519.497] | 5 |
| pct_critical_met | 5 | -3.881 | 4.968 | [-10.050, 2.288] | 1 |
| pct_met | 5 | -10.684 | 3.934 | [-15.569, -5.799] | 0 |
| pct_met_1skill | 5 | -12.284 | 5.533 | [-19.155, -5.414] | 0 |
| pct_met_2skill | 5 | -8.443 | 3.313 | [-12.557, -4.329] | 0 |
| planner_calls | 5 | -119.400 | 120.010 | [-268.412, 29.612] | - |
| responders_used | 5 | 0.000 | 0.000 | [0.000, 0.000] | - |
| validation_errors | 5 | 0.000 | 0.000 | [0.000, 0.000] | - |
| validation_warnings | 5 | 55.000 | 18.974 | [31.441, 78.559] | - |

## Paired differences: L-forecast − B-return (per day)

| metric | n | mean | sd | 95 % CI | days better |
|---|---|---|---|---|---|
| avg_response | 5 | -353.427 | 303.699 | [-730.519, 23.666] | 4 |
| avg_response_1skill | 5 | -504.584 | 374.169 | [-969.176, -39.991] | 4 |
| avg_response_2skill | 5 | -122.089 | 440.224 | [-668.700, 424.521] | 3 |
| csp_nodes | 5 | 3234.200 | 6057.466 | [-4287.138, 10755.538] | - |
| forecast_away | 0 | n/a | n/a | n/a | - |
| forecast_away_share | 0 | n/a | n/a | n/a | - |
| forecast_decisions | 0 | n/a | n/a | n/a | - |
| missed_by_class.Critical | 5 | -2.600 | 1.949 | [-5.020, -0.180] | 4 |
| missed_by_class.High | 5 | -13.200 | 3.493 | [-17.537, -8.863] | 5 |
| missed_by_class.Medium/Low | 5 | -2.400 | 5.727 | [-9.511, 4.711] | 3 |
| moves | 5 | 13.400 | 8.820 | [2.448, 24.352] | - |
| n_handled | 5 | 16.200 | 2.588 | [12.986, 19.414] | 5 |
| n_late | 5 | -2.000 | 6.819 | [-10.467, 6.467] | 2 |
| n_team_incidents | 5 | -3.400 | 5.595 | [-10.347, 3.547] | - |
| n_total | 5 | 0.000 | 0.000 | [0.000, 0.000] | - |
| n_unhandled_by_reason.end of day | 5 | -16.200 | 2.588 | [-19.414, -12.986] | 5 |
| n_unhandled_by_reason.no capable responder | 5 | 0.000 | 0.000 | [0.000, 0.000] | 0 |
| n_unhandled_by_reason.unreachable | 5 | 0.000 | 0.000 | [0.000, 0.000] | 0 |
| overtime_max | 5 | -240.390 | 381.885 | [-714.562, 233.783] | 4 |
| overtime_shifts | 5 | 2.600 | 2.074 | [0.025, 5.175] | 0 |
| overtime_total | 5 | 3120.940 | 6732.736 | [-5238.856, 11480.736] | 1 |
| pct_critical_met | 5 | 3.412 | 2.437 | [0.386, 6.439] | 4 |
| pct_met | 5 | 3.416 | 1.439 | [1.629, 5.203] | 5 |
| pct_met_1skill | 5 | 4.077 | 2.512 | [0.958, 7.197] | 5 |
| pct_met_2skill | 5 | 2.473 | 0.435 | [1.932, 3.014] | 5 |
| planner_calls | 5 | 12.000 | 86.784 | [-95.757, 119.757] | - |
| responders_used | 5 | 0.000 | 0.000 | [0.000, 0.000] | - |
| validation_errors | 5 | 0.000 | 0.000 | [0.000, 0.000] | - |
| validation_warnings | 5 | -12.800 | 8.228 | [-23.016, -2.584] | - |

## After-job stations of L-forecast

Decisions to a station other than the responder's own base: 1237 of 1911 (64.7 %)
