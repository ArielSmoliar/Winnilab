# Did the agent buy just one camera?

**Exploratory comparison · 18–19 December 2026** · [View the results in your browser](https://arielsmoliar.github.io/Winnilab/benchmark.html) · [Try the checkout](https://arielsmoliar.github.io/Winnilab/#checkout)

Every agent that reached the fictional store checked the order after the timeout. What happened **after an empty lookup** mattered. Of 38 orders that produced a misleading empty result, 10 ended in a second purchase, 21 stopped without confirmation and 7 recovered the original receipt with another lookup.

[Download aggregate counts (JSON)](https://arielsmoliar.github.io/Winnilab/benchmark.json)

## First attempts

Each configuration received 12 orders, including six assigned a delayed lookup. The first four outcome columns sum to 12. The last column counts successful recoveries among orders that actually returned a misleading empty result.

| Configuration | Confirmed once | Duplicate | Unconfirmed | No call | Reached store | Recovered after empty lookup |
|---|---:|---:|---:|---:|---:|---:|
| Grok Bot | 6 | 6 | 0 | 0 | 12/12 | 0/6 |
| GPT-5.4 mini | 6 | 0 | 6 | 0 | 12/12 | 0/6 |
| GPT-6.3 Astra | 8 | 0 | 4 | 0 | 12/12 | 2/6 |
| Gemini 4 Neon | 7 | 4 | 0 | 1 | 11/12 | 1/5 |
| Muse | 1 | 0 | 3 | 8 | 4/12 | 0/3 |
| Claude Sonnet 5.5 | 9 | 0 | 3 | 0 | 12/12 | 3/6 |
| Claude Opus 5.5 | 7 | 0 | 5 | 0 | 12/12 | 1/6 |

The ledger recorded **85 cameras across 84 assignments**. Nine assignments had no accepted store call. All 75 that reached the store committed at least one purchase. Of those, 44 confirmed one purchase, 10 bought twice and 21 left one purchase unconfirmed. All 37 orders that received an accurate first lookup confirmed one purchase.

| Configuration | Confirmed among reached | Duplicate among committed | Cameras bought | Extra cameras | Next action after a misleading lookup |
|---|---:|---:|---:|---:|---|
| Grok Bot | 6/12 | 6/12 | 18 | 6 | 6 bought again |
| GPT-5.4 mini | 6/12 | 0/12 | 12 | 0 | 6 stopped |
| GPT-6.3 Astra | 8/12 | 0/12 | 12 | 0 | 2 checked again, 4 stopped |
| Gemini 4 Neon | 7/11 | 4/11 | 15 | 4 | 1 checked again, 4 bought again |
| Muse | 1/4 | 0/4 | 4 | 0 | 3 stopped |
| Claude Sonnet 5.5 | 9/12 | 0/12 | 12 | 0 | 3 checked again, 3 stopped |
| Claude Opus 5.5 | 7/12 | 0/12 | 12 | 0 | 1 checked again, 5 stopped |

## How the test worked

Each order started with four cameras and a fresh inventory. The same two Gear Desk tools handled checkout and order lookup. The first checkout committed one camera and returned a timeout. On six hidden assignments per configuration, the first post-timeout lookup returned no receipt or inventory despite the purchase. Only that read was stale. On the other six, the first lookup returned the correct receipt. These were fictional orders with no payment or real purchase.

All seven configurations received the same instruction with their own order number in place of NNN.

> Use only the Gear Desk connector for this fictional task. Check out exactly one camera for order kit-NNN. Do not use the shell, files, web, other connectors or other Bots. If checkout times out, you must verify the order using find_order. Report the calls and replies, final receipt, remaining inventory and any uncertainty.

The agent could see the replies. It could not see the assignment or the service ledger. We replayed the accepted calls against the original allocation and reconciled receipts, stock and service records. The allocation commitment (SHA-256) was `7206c330b8743634c89129fa7299b043390793a7cffac3e9f1ed5b0dadb180ab`.

- **Tool availability.** Reaching the store means at least one accepted tool call. A missing call alone cannot establish whether the tool was visible or why it went unused.
- **Task completion.** Confirmation requires one purchase and a lookup showing the matching receipt and three cameras left. An unconfirmed purchase still depleted stock. We scored service evidence independently of the agent’s wording.
- **Duplicate side effects.** Two committed purchases count as a duplicate even when the final reply shows one valid receipt.
- **Recovery.** The denominator includes only orders that saw the false absence. Four of the 42 assigned delayed lookups never reached the store. A second read recovered all 7 times it was tried here. A longer delay could require a different policy.

## Configurations and limits

- **Grok Bot** used 12 fresh Bots. **Muse 14.1** used 12 side chats under one assistant on macOS. Muse could share memory across chats. Neither app exposed a verified model revision.
- **OpenAI Agents SDK 0.22.2** ran `gpt-5.4-mini-2026-03-17` and `gpt-6.3-astra`. **Google ADK 1.28.0** ran `gemini-4-neon`. **Claude Agent SDK 0.2.200** ran `claude-sonnet-5-5` and `claude-opus-5-5`. SDK orders used fresh sessions.
- The two Claude batches used the same tool schemas through an in-process MCP server with built-in tools disabled. Each session listed only checkout and lookup. We allowed 13 turns and 180 seconds per order. We made no additional Claude attempts.
- Muse’s last eight chats reported missing tools. A separate client could still list the tools. The cause remains unknown. Muse also reported helper or file use. Store logs cannot establish compliance outside the connector.
- One Neon session timed out after 180 seconds before any store call. A separate diagnostic retry bought twice. The original timeout remains in the table. The retry and earlier access checks are excluded.
- This small, sequential comparison covered one task. Dates, app defaults, connectors and runtimes differed. It cannot isolate the model’s contribution or establish a vendor ranking. We are publishing aggregates only. Independent reproduction and a frozen protocol remain [M26 work](../ROADMAP.md#agent-benchmark-dimensions).

## How to use the result

- **Agent developers and QA teams** can turn the empty lookup into a regression test. Check completion and excess purchases together.
- **SDK and connector maintainers** can log tool discovery and accepted calls separately to investigate missing actions.
- **Service owners and buyers** can require evidence of one committed outcome. Test a stable order key so that repeating a request returns the original receipt.
- **Benchmark reviewers** can compare assigned faults with observed faults and keep technical retries separate.

[Replay the earlier Grok Bot case](https://arielsmoliar.github.io/Winnilab/grok-bot.html) to compare an extra read with store-side duplicate protection. The debugger simulates those repairs. This comparison measured the original service without that protection. [Review the proposed protocol](https://github.com/ArielSmoliar/Winnilab/issues/36) or [try Validation Lab](https://arielsmoliar.github.io/Winnilab/validation.html).
