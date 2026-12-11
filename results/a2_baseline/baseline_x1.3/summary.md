# A2 evaluation summary

Source: generator seed 73, split evaluation, days 0-4, demand scale 1.3
Configuration: planner=csp, tau=0.5, after_job=on-site, congested_multiplier=1.5, traffic_multipliers=Low=1,Medium=1.2,High=1.5, unobserved_traffic=initial, hmm_init=pi_is_t1, csp_node_limit=50, validate=yes, use_bayes=yes, use_hmm=yes; kernels=team, duty_rule=overtime, event_timing=tick, tick=15, day_end=43200, after_job=on-site
Command: python src/experiments/evaluate.py --seed 73 --split evaluation --days 5 --demand-scale 1.3 --after-job on-site return --csp-node-limit 50 --out outputs/a2_eval/baseline_x1.3

Days: 5

## Means over days

| metric | B-onsite | B-return |
|---|---|---|
| avg_response | 3120.234 | 4641.288 |
| avg_response_1skill | 2821.214 | 4587.357 |
| avg_response_2skill | 3538.071 | 4696.311 |
| csp_nodes | 129975.600 | 120920.600 |
| missed_by_class.Critical | 54.400 | 59.800 |
| missed_by_class.High | 83.000 | 111.600 |
| missed_by_class.Medium/Low | 219.800 | 259.600 |
| moves | 0.000 | 366.600 |
| n_handled | 458.800 | 370.600 |
| n_late | 289.400 | 275.000 |
| n_team_incidents | 57.400 | 48.200 |
| n_total | 526.600 | 526.600 |
| n_unhandled_by_reason.end of day | 67.800 | 156.000 |
| n_unhandled_by_reason.no capable responder | 0.000 | 0.000 |
| n_unhandled_by_reason.unreachable | 0.000 | 0.000 |
| overtime_max | 2917.408 | 2923.578 |
| overtime_shifts | 69.200 | 63.800 |
| overtime_total | 86423.735 | 72702.528 |
| pct_critical_met | 25.711 | 18.418 |
| pct_met | 32.684 | 18.584 |
| pct_met_1skill | 38.021 | 21.660 |
| pct_met_2skill | 24.836 | 13.919 |
| planner_calls | 2752.000 | 2620.600 |
| responders_used | 30.000 | 30.000 |
| validation_errors | 0.000 | 0.000 |
| validation_warnings | 439.000 | 506.800 |

## Paired differences: B-return − B-onsite (per day)

| metric | n | mean | sd | 95 % CI | days better |
|---|---|---|---|---|---|
| avg_response | 5 | 1521.054 | 414.182 | [1006.779, 2035.329] | 0 |
| avg_response_1skill | 5 | 1766.143 | 779.511 | [798.251, 2734.034] | 0 |
| avg_response_2skill | 5 | 1158.240 | 535.050 | [493.887, 1822.592] | 0 |
| csp_nodes | 5 | -9055.000 | 10393.293 | [-21959.978, 3849.978] | - |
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
