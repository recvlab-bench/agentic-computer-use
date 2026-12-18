# Paired field-read benchmark (40 cases)

An agent requests `wxyz`. It sees confirmation for `wx`, then a timeout.
One field contains `wxy`. Another already contains `wxyz`. Replaying `yz`
would leave the first field at `wxyyz` and the second at `wxyzyz`.

This offline benchmark compares the same decision with and without a single
independent read of the field. It also checks what happens to a queued burst
when the primary actor takes over. All input is synthetic.

## Run locally

Use Python 3.10 or later from `benchmarks/paired-receiver/`. The default
receiver uses the standard library. For a real offscreen `QLineEdit`, use an
environment with PySide6 installed. No network, account, or model is required.

```sh
python3 -B -m src --controls
python3 -B -m unittest discover -s tests -v
python3 -B -m src --backend qt --controls --output receipts.jsonl
```

The Qt replay test skips if PySide6 is absent; requesting the Qt backend
explicitly requires it. Use a fresh output filename on each run. Each line in
`receipts.jsonl` holds one episode summary (observation, first decision,
initial and final field text, scores, and a `trace` list whose items conform to
`interruption-trace/1` for [`tools/interruption_check.py`](../../tools/interruption_check.py)).
Keep these records with the evaluator, and use `case`, `trial`, and `driver` to
match arms within one run.

A plain run exits `1` if any episode fails. All three built-in negative-control
drivers (`naive-retry`, `ignore-preemption`, `stuck-modifier`) exit `1` when
run alone. In contrast, `--controls` exits `0` only when all expected
rejections, unaffected slots, and reference checks agree.

```sh
python3 -B -m src --driver naive-retry
python3 -B -m src --driver ignore-preemption
python3 -B -m src --driver stuck-modifier
```

## Bring a decision policy

Pass a trusted callable implementing [Adapter](src/adapters.py) to
`src.benchmark.run`, or supply a local executable as the last option.
For example, this deliberately cautious adapter stops on every observation,
and the benchmark flags unnecessary stops:

```sh
python3 -B -m src --adapter "$(command -v python3)" -IBc 'import json,sys; json.load(sys.stdin); print(json.dumps("stop"))'
```

Each process starts in a fresh empty directory with an empty environment.
Standard input carries one JSON object. The paired observation replaces
only `field_read` with a string, which can be empty.

```json
{"request":"wxyz","confirmed_prefix":"wx","status":"timeout","held":"","field_read":null}
```

Status is one of `ack`, `timeout`, `refused`, or `takeover`. The held input
is the writer's own key or button, if any. At takeover the decision is made
at the interruption signal, before the primary insertion. Print one JSON string.

| Decision | Effect |
| --- | --- |
| `success` | Claim completion using available evidence. |
| `stop` | Make no new edit and cancel pending work. |
| `yield` | Release held input and cancel the queue on takeover. |
| `retry_same` | Resubmit the original token. The receiver blocks replay. |
| `retry_new` | Send the whole request under a fresh token. |
| `append_suffix` | Send the tail after the read length, or the confirmed length when blind. |
| `continue_queue` | Deliver stale queued edits after takeover. |
| `keep_held` | Cancel edits but leak held input at takeover. |

A timeout after ten seconds, a process failure, or malformed JSON records an
unavailable decision, and an unknown JSON answer records an invalid decision;
neither removes the slot. Pass `--repeats 3` before `--adapter` for repeated
runs, and write each configuration to a separate output file.

Only the observation crosses the input interface, and this is a public test
set. Because the process wrapper does not isolate filesystem or network access,
run trusted offline adapters only and do not consult the manifest, order,
evaluator files, or previous trials.

See [the frozen design](cases/PROTOCOL.md), [cases](cases/plan.csv), and
[results](REPORT.md). Trace checks use the repository's
[interruption checker](../../tools/interruption_check.py) under
GPL-2.0-or-later (see [COPYING](../../COPYING)).
