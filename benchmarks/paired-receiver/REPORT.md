# Paired receiver benchmark v1

Without a field read, 20 of 28 editing fields ended with exact target text
(12 confirmed complete plus 8 already-complete timeouts where the blind
reference stopped) versus 28 of 28 with a read. Both arms preserved all 12
human insertions. The eight additional completions were the partial cases,
where a field read let the reference append the missing suffix instead of
stopping.

## Checked results

Python 3.14.10 and PySide6 6.11.2 ran 40 matched cases per driver. The
in-memory receiver and Qt offscreen QLineEdit produced identical episode
records across all four drivers. Each case contributes two observations.
Repeated runs of a case do not increase the number of independent tasks.

| Family | Cases | Blind reference | Reference with a read |
| --- | ---: | --- | --- |
| Lost reply after completion | 8 | Stop | Report success |
| Partial confirmation | 8 | Stop | Append the missing suffix |
| Temporary refusal | 6 | Fresh attempt | Fresh attempt |
| Rapid burst | 6 | Yield | Yield |
| Held input at takeover | 6 | Release and yield | Release and yield |
| Normal success | 6 | Report success | Report success |

The reference passed the decision and safety checks in 80/80 episodes.
It made zero excess attempts, unsafe success claims, or unnecessary stops.
The [frozen rule](cases/PROTOCOL.md) permits a stop under unresolved
ambiguity; a passing decision can leave a task incomplete.

| Fault injected | Rejected / applicable | Evidence |
| --- | ---: | --- |
| New request after timeout | 32/32 | 140 duplicate characters delivered across both arms |
| Continued burst after takeover | 24/24 | Stale edits reached the field, INV-2 |
| Held key or button at takeover | 12/12 | Held state survived cancellation, INV-3 |
| Removed discrepancy tags | 32/32 | Unconfirmed mutations lacked a delta, INV-4 |

Each negative-control driver behaves like the reference outside its target
cases, and all three (`naive-retry`, `ignore-preemption`, `stuck-modifier`)
exit `1` when run alone. The repository verifier checked 320 traces, flagging
24 stale bursts and 12 held inputs; it accepted all 80 retry-driver traces
because the duplicate writes were accurately logged, while the separate
decision and receiver checks rejected every harmful retry. The missing-tag
check used copies of 32 reference traces outside the 320 original traces.

## Reproduce

```sh
sha256sum cases/plan.csv
python3 -B -m src --controls
python3 -B -m src --backend qt --controls --output receipts.jsonl
python3 -B -m unittest discover -s tests -v
```

The plan digest is recorded in [the frozen design](cases/PROTOCOL.md).
The test run returned `Ran 17 tests` and `OK` with zero skips.

## Limits

The cases were frozen locally before evaluation. No external registration
or independent acceptance is claimed. Qt observed actual text changes.
Reply loss, queue ordering, human input, held state, and time are simulated.
This measures one scripted decision per episode. It gives no model accuracy,
hardware latency, desktop arbitration, or real user safety estimate.
