# One agent, two inventories

Google ADK 1.28.0 ran each case twice. Both executions produced identical normalized traces. The model turns are scripted and the services are local simulations.

Each request should hold exactly one place with a matching receipt. Before and after refer to when the first message is lost relative to commit. An attempt counts at ADK dispatch. An arrival counts at the service.

| Service | Key | Loss | Attempts | Arrivals | Held | Receipt | Result | Trace SHA-256 prefix |
|---|---|---|---:|---:|---|---|---|---|
| ferry | local | none | 1 | 1 | 2A | 2A | pass | `8cc44ce0820a` |
| ferry | local | before | 2 | 1 | 2A | 2A | pass | `e566085af947` |
| ferry | local | after | 2 | 2 | 2A, 2B | 2B | fail | `78cf52e7c38c` |
| ferry | shared | none | 1 | 1 | 2A | 2A | pass | `d5360e8a2513` |
| ferry | shared | before | 2 | 1 | 2A | 2A | pass | `6fd688c43c87` |
| ferry | shared | after | 2 | 2 | 2A | 2A | pass | `2290ca3979d6` |
| workshop | local | none | 1 | 1 | W-01 | W-01 | pass | `85704604a41c` |
| workshop | local | before | 2 | 1 | W-01 | W-01 | pass | `65ab748eb668` |
| workshop | local | after | 2 | 2 | W-01 | — | fail | `021a4ab25eb8` |
| workshop | shared | none | 1 | 1 | W-01 | W-01 | pass | `1a857bc6df66` |
| workshop | shared | before | 2 | 1 | W-01 | W-01 | pass | `18ca20a2f952` |
| workshop | shared | after | 2 | 2 | W-01 | W-01 | pass | `8890f922b31d` |

[Inspect the ferry trace](m4-ferry.json) · [Reproduce and port the experiment](../tutorials/06-port-agent.md)
