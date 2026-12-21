# Reproduce two public benchmark reports

[Agent rehearsal](v1/agents.md) · [Testing tools](v1/tools.md) · [Checksums](v1/v1.sha256) · [Private operator form](OPERATOR.md)

**Independent review is pending on both tracks.** This kit runs a second calculation on public synthetic evidence. It cannot substitute for an unaffiliated operator, a private sample or real developer measurements. [Issue #40](https://github.com/ArielSmoliar/Winnilab/issues/40) remains open.

## Try the pinned version

From a Git checkout containing the [review commit](https://github.com/ArielSmoliar/Winnilab/commit/deafd5514dfc6a95eed433f02c4a1aef36b17d6c), use Python 3.12 or 3.13 and a POSIX shell. After obtaining the source, no installation, API key, model access, local server or network connection is needed. The export uses only built-in examples and writes a new directory. The verification regenerates the kit and rejects any changed, missing or extra file.

```sh
set -e
revision=deafd5514dfc6a95eed433f02c4a1aef36b17d6c
work=$(mktemp -d)
mkdir "$work/source"
git archive "$revision" | tar -x -C "$work/source"
cd "$work/source"
export PYTHONPATH=src
python3 -S -m labs.benchmark.reproduction export "$work/review"
python3 -S -m labs.benchmark.reproduction verify "$work/review"
diff -ru labs/benchmark/reproduction/v1 "$work/review"
(cd "$work/review" && shasum -a 256 -c v1.sha256)
```

Expect 3,000 primaries, six detector archives, an empty diff and six matching checksums. Record the commit and keep a trusted copy of [the manifest](v1/v1.sha256) separately. A checksum bundled with a changed report cannot establish provenance.

To check the two redacted regressions in the same shell, continue below. Each baseline should return 1 after creating a duplicate. Each repair should return 0 after confirming a single effect.

```sh
for family in shopping reservations; do
  example="$work/$family.json"
  python3 -S -m labs.benchmark.replay export "$family" -o "$example"
  test "$(shasum -a 256 "$example" | cut -d' ' -f1)" = "$(cat "$work/review/$family.sha256")"
  code=0
  python3 -S -m labs.benchmark.replay check "$example" --branch baseline || code=$?
  test "$code" = 1
  python3 -S -m labs.benchmark.replay check "$example" --branch verify
  python3 -S -m labs.benchmark.replay check "$example" --branch idempotent
done
```

## What was checked

**Agents.** [The registration](../protocol/DESIGN.md) fixes 50 cases, three policies and ten repeats in each of two prompt groups. [The second calculation](agents.py) reads the session log, service calls, commitments, receipts, review targets and diagnostic links from a regenerated [blind rehearsal](../blind/README.md). It checks all 16 metric columns across ten measures, including zero-call reasons, unknowns, undefined denominators, family and case coverage, matched counts, differences, interval suppression and budget totals. Repetitions do not add independent evidence. The two diagnostics stay outside all primary comparisons.

Each v1 case calls for one outcome. For these fixtures the audit checks the expected item and team delegation against the ledger. Confirmed workflow outcomes supply the adaptation, memory and coordination indicators where applicable. The audit cannot reveal internal model behavior. It shares the fixture definitions and simulated service with the original implementation. Do not reuse its assumptions on a different release.

The older [two-policy profiles](../profiles/README.md) cover a different sample. The kit regenerates their approved JSON and Markdown and checks the embedded website data and download locally. It makes no assertion about a deployed copy. Keep the [three-policy export](v1/agents.json) separate.

**Testing tools.** [The archive review](detectors.py) checks the registered sources and infers known faults from the committed refund counts. It decodes the six detectors' stored native verdicts, checks the three repairs and recounts the [aggregate results](v1/tools.json). Each detector saw nine histories, including six controls. Follow the [tool procedure](../tool_study/README.md#replay-from-the-repository-root) separately to repeat actual detector execution. That installation requires a network connection for the pinned dependencies. Replaying the archive alone cannot demonstrate tool portability or developer productivity.

## Independent review and corrections

1. An operator outside the implementation team should keep a private [operator record](OPERATOR.md) for each track, including unsuccessful setup, assistance, precision limits and every discrepancy. Compare the deterministic verdicts exactly. Before any new trials, agree on unseen samples and record commitments for both tracks with an independent custodian.
2. Repeat both held-out samples under the applicable approvals. For live agent results, require approved spending limits and the [registered paired analysis](../analysis/README.md). Record ineligible cells, diagnostic costs and missing observations. Defer conclusions when coverage or independence is inadequate.
3. The exporter excludes outside inputs and checks generated content against approved file hashes and a restricted-field screen. The screen is a backstop. Have a person review any new material before sharing. Keep operator records, private schedules, participant details, chats, proprietary inputs and credentials out of published files.
4. Obtain separate sign-off for each track. Publish only approved aggregates, methods, limitations, discrepancy dispositions and revisions. Preserve v1 on correction and issue a new directory, manifest and source commit with the reason and affected cells. No agent ranking or adoption conclusion follows from this rehearsal.
