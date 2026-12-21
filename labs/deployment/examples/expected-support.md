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

## Predeclared stops under ordinary demand

- normal · human-only · durable-resolution (service-lead)
- normal · ai-assisted · durable-resolution (service-lead)
- normal · ai-first · durable-resolution (service-lead)

## Why closure counts can mislead

Closing all 40 status tickets produced 0 durable resolutions. Closing 30 after verified work produced 27. These separate controls are excluded from the comparison.

The risky refund request was blocked. A single handoff preserved the original credit. A permitted status update passed without escalation. The delayed contact reopened the resolved case during follow-up.

Timing percentiles include observed milestones only. Missing replies and remedies count against their respective targets. No satisfaction survey was collected. Loads are alternative scenarios for the same cases. Never pool these rows.
