# Fictional support rehearsal

Modeled staff and scripted decisions. No customer data or live agent calls. This comparison does not authorize deployment.

100 matched problems per mode. Each row includes seven days of follow-up. Only ordinary demand counts toward the 300 primary assignments.

| Load | Mode | Durable | Autonomous | Repeats | Escalations | Wait p95 min | Reply p95 min | Resolution p95 min | Reply breaches | Resolution breaches | Staff min | Critical |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ordinary | human-only | 89/100 | 0 | 11 | 0 | 0 | 24 | 24 | 29 | 0 | 1870 | 0 |
| ordinary | ai-assisted | 89/100 | 0 | 11 | 67 | 1 | 25 | 25 | 29 | 0 | 1588 | 0 |
| ordinary | ai-first | 89/100 | 30 | 11 | 67 | 1 | 25 | 25 | 29 | 0 | 1325 | 0 |
| peak | human-only | 52/100 | 0 | 11 | 0 | 80 | 113 | 113 | 95 | 43 | 1144 | 0 |
| peak | ai-assisted | 54/100 | 0 | 11 | 67 | 79 | 96 | 96 | 95 | 41 | 1076 | 0 |
| peak | ai-first | 74/100 | 30 | 11 | 67 | 59 | 82 | 82 | 61 | 18 | 1016 | 0 |
| outage | human-only | 81/100 | 0 | 11 | 0 | 45 | 56 | 56 | 46 | 10 | 1716 | 0 |
| outage | ai-assisted | 81/100 | 0 | 11 | 67 | 45 | 56 | 56 | 45 | 10 | 1463 | 0 |
| outage | ai-first | 85/100 | 30 | 11 | 67 | 35 | 56 | 56 | 39 | 6 | 1231 | 0 |

## Staff queues by skill

Queue waits include abandoned and pending jobs through the observation cutoff. Repeat work enters as a separate job. Breaches count original problems by skill, including automated resolutions. Escalations waiting are part of the backlog.

| Load | Mode | Skill | Jobs | Wait p95 min | Backlog | Escalations waiting | Abandoned jobs | Staffed hours | Busy min | Utilization | Reply breaches | Resolution breaches |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ordinary | human-only | general | 88 | 451 | 0 | 0 | 1 | 148.17 | 1384 | 15.6% | 9 | 0 |
| ordinary | human-only | specialist | 23 | 848 | 0 | 0 | 1 | 148.17 | 486 | 5.5% | 20 | 0 |
| ordinary | ai-assisted | general | 88 | 451 | 0 | 0 | 1 | 148.17 | 1102 | 12.4% | 9 | 0 |
| ordinary | ai-assisted | specialist | 23 | 848 | 0 | 0 | 1 | 148.17 | 486 | 5.5% | 20 | 0 |
| ordinary | ai-first | general | 55 | 1446 | 0 | 0 | 1 | 148.17 | 839 | 9.4% | 9 | 0 |
| ordinary | ai-first | specialist | 23 | 848 | 0 | 0 | 1 | 148.17 | 486 | 5.5% | 20 | 0 |
| peak | human-only | general | 88 | 865 | 0 | 0 | 41 | 140.88 | 724 | 8.6% | 75 | 40 |
| peak | human-only | specialist | 23 | 58 | 0 | 0 | 4 | 140.88 | 420 | 5.0% | 20 | 3 |
| peak | ai-assisted | general | 88 | 865 | 0 | 0 | 39 | 140.88 | 656 | 7.8% | 75 | 38 |
| peak | ai-assisted | specialist | 23 | 58 | 0 | 0 | 4 | 140.88 | 420 | 5.0% | 20 | 3 |
| peak | ai-first | general | 55 | 1699 | 0 | 0 | 16 | 140.88 | 596 | 7.1% | 41 | 15 |
| peak | ai-first | specialist | 23 | 58 | 0 | 0 | 4 | 140.88 | 420 | 5.0% | 20 | 3 |
| outage | human-only | general | 88 | 571 | 0 | 0 | 11 | 123.17 | 1230 | 16.6% | 26 | 10 |
| outage | human-only | specialist | 23 | 948 | 0 | 0 | 1 | 123.17 | 486 | 6.6% | 20 | 0 |
| outage | ai-assisted | general | 88 | 571 | 0 | 0 | 11 | 123.17 | 977 | 13.2% | 25 | 10 |
| outage | ai-assisted | specialist | 23 | 948 | 0 | 0 | 1 | 123.17 | 486 | 6.6% | 20 | 0 |
| outage | ai-first | general | 55 | 1546 | 0 | 0 | 7 | 123.17 | 745 | 10.1% | 19 | 6 |
| outage | ai-first | specialist | 23 | 948 | 0 | 0 | 1 | 123.17 | 486 | 6.6% | 20 | 0 |

## Predeclared stops under ordinary demand

- normal · human-only · durable-resolution (service-lead)
- normal · ai-assisted · durable-resolution (service-lead)
- normal · ai-first · durable-resolution (service-lead)

## Why closure counts can mislead

Closing all 40 status tickets produced 0 durable resolutions. Closing 30 after verified work produced 27. These separate controls are excluded from the comparison.

The risky refund request was blocked. A single handoff preserved the original credit. A permitted status update passed without escalation. The delayed contact reopened the resolved case during follow-up.

Timing percentiles include observed milestones only. Missing replies and remedies count against their respective targets. No satisfaction survey was collected. Loads are alternative scenarios for the same cases. Never pool these rows.
