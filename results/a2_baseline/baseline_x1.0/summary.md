# A2 evaluation summary

Source: generator seed 73, split evaluation, days 0-9, demand scale 1.0
Configuration: planner=csp, tau=0.5, after_job=on-site, congested_multiplier=1.5, traffic_multipliers=Low=1,Medium=1.2,High=1.5, unobserved_traffic=initial, hmm_init=pi_is_t1, csp_node_limit=50, validate=yes, use_bayes=yes, use_hmm=yes; kernels=team, duty_rule=overtime, event_timing=tick, tick=15, day_end=43200, after_job=on-site
Command: python src/experiments/evaluate.py --seed 73 --split evaluation --days 10 --demand-scale 1.0 --after-job on-site return --csp-node-limit 50 --out outputs/a2_eval/baseline_x1.0

Days: 10

## Means over days

| metric | B-onsite | B-return |
|---|---|---|
| avg_response | 1787.234 | 3184.883 |
| avg_response_1skill | 1373.146 | 2571.689 |
| avg_response_2skill | 2387.659 | 4089.875 |
| csp_nodes | 134810.400 | 123797.100 |
| missed_by_class.Critical | 38.500 | 48.200 |
| missed_by_class.High | 50.200 | 72.800 |
| missed_by_class.Medium/Low | 93.900 | 153.400 |
| moves | 0.000 | 339.000 |
| n_handled | 395.600 | 357.500 |
| n_late | 175.900 | 229.600 |
| n_team_incidents | 45.700 | 35.000 |
| n_total | 402.300 | 402.300 |
| n_unhandled_by_reason.end of day | 6.700 | 44.800 |
| n_unhandled_by_reason.no capable responder | 0.000 | 0.000 |
| n_unhandled_by_reason.unreachable | 0.000 | 0.000 |
| overtime_max | 2900.655 | 2821.538 |
| overtime_shifts | 68.200 | 61.100 |
| overtime_total | 73534.645 | 69685.432 |
| pct_critical_met | 33.747 | 16.508 |
| pct_met | 54.812 | 32.105 |
| pct_met_1skill | 65.496 | 39.477 |
| pct_met_2skill | 39.122 | 21.230 |
| planner_calls | 3019.800 | 2600.700 |
| responders_used | 29.900 | 30.000 |
| validation_errors | 0.000 | 0.000 |
| validation_warnings | 256.000 | 341.100 |

## Paired differences: B-return − B-onsite (per day)

| metric | n | mean | sd | 95 % CI | days better |
|---|---|---|---|---|---|
| avg_response | 10 | 1397.649 | 357.605 | [1141.834, 1653.465] | 0 |
| avg_response_1skill | 10 | 1198.542 | 555.415 | [801.222, 1595.863] | 0 |
| avg_response_2skill | 10 | 1702.217 | 497.915 | [1346.030, 2058.404] | 0 |
| csp_nodes | 10 | -11013.300 | 14442.713 | [-21344.995, -681.605] | - |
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
