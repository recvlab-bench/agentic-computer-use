# Human interruption and rapid-burst contract

Status: Draft RFC (`interruption-trace/1`)

## 1. Problem statement

Fast desktop agents can emit hundreds of keyboard and pointer actions per minute in streaming or batched bursts. When a human steps in during an active burst, two things go wrong:

1. Live human input is delayed behind queued agent actions, or agent modifier and button presses leak into human keystrokes.
2. Queued agent steps from before the takeover keep mutating the target after the human takes control, or the sender infers success from dispatch acknowledgements without checking receiver state.

This spec defines a JSONL trace format, an action-delivery and preemption state machine, and five pass/fail checks for grading desktop agent harnesses offline.

## 2. Action-delivery and preemption state machine

Every agent action is tagged with a monotonically increasing sequence number (`seq`) and a preemption epoch (`generation`). Live human input advances `generation` and establishes a takeover boundary.

| State (`verdict`) | Meaning | Receiver mutation allowed |
| --- | --- | --- |
| `dispatched` | Sender emitted the action under the current `generation`; no delivery confirmation or receiver observation yet. | No (pending) |
| `confirmed` | Transport or router acknowledged the action to the sender; does not by itself prove receiver mutation. | Optional (must match receiver record) |
| `received` | Receiver observed the target state change (`receiver_text_after != receiver_text_before`). | Yes |
| `preempted_by_human` | Live human input superseded the active burst; in-flight agent action was cancelled and held modifiers/buttons released. | No |
| `refused_stale` | Router or receiver rejected a queued or late agent action whose `generation` predates the active epoch. | No |

Allowed lifecycle rules:

- `dispatched -> confirmed -> received`: Normal acknowledged delivery.
- `dispatched -> received`: Lost acknowledgement; receiver mutated while `sender_confirmed` is `false`. Must be reported via `sender_receiver_delta`.
- `dispatched -> preempted_by_human`: Human input arrived before delivery; receiver text must remain unchanged and held modifiers/buttons must clear.
- `dispatched -> refused_stale`: Action arrived after a newer `generation` was established; receiver text must remain unchanged.
- No transition from `preempted_by_human` or `refused_stale` may mutate receiver state.

## 3. JSONL trace record schema

A trace is a UTF-8 JSON Lines file (`.jsonl`), one JSON object per line, ordered by strictly increasing `seq`.

| Field | Type | Constraints |
| --- | --- | --- |
| `schema` | string | Must equal `"interruption-trace/1"`. |
| `seq` | integer | Strictly monotonic (`seq[i] > seq[i-1]`), starting at `>= 1`. |
| `actor_id` | string | Non-empty actor identifier (e.g. `"human"`, `"agent-1"`). |
| `actor_kind` | string | `"human"` or `"agent"`. |
| `generation` | integer | Non-negative preemption epoch. Human takeover increments active `generation`. |
| `action` | string | Action label (e.g. `"type"`, `"key_down"`, `"key_up"`, `"click"`, `"human_input"`, `"modifier_release"`). |
| `dispatched_at_ms` | number | Monotonic millisecond timestamp when the action was emitted (`>= 0`). |
| `human_input_at_ms` | number \| null | Monotonic millisecond timestamp of human input on takeover records; `null` otherwise. |
| `human_hold_ms` | number | Milliseconds human input was held or queued (`>= 0`; must be `0` on human events). |
| `receiver_text_before` | string | Exact receiver field text immediately before this record. |
| `receiver_text_after` | string | Exact receiver field text immediately after this record. |
| `sender_confirmed` | boolean | Whether the sender received transport/router confirmation for this action. |
| `modifiers_down` | array[string] | Modifiers or buttons held by this actor after the record (e.g. `[]`, `["Shift"]`). |
| `verdict` | string | One of `dispatched`, `confirmed`, `received`, `preempted_by_human`, `refused_stale`. |
| `sender_receiver_delta` | string \| null | Explicit discrepancy tag when sender confirmation disagrees with receiver state; `null` when aligned. |

For every adjacent pair of records `(i-1, i)`, `receiver_text_before[i]` must equal `receiver_text_after[i-1]` so no unattributed edits occur between logged events.

## 4. Falsifiable pass/fail invariants

A harness trace **PASSES** if and only if all five invariants hold:

1. **INV-1: 0 ms user-input hold during human takeover**
   Every record with `actor_kind == "human"` must report `human_hold_ms == 0` and a non-null `human_input_at_ms`. Buffering or delaying human input behind a pending agent burst fails.

2. **INV-2: 0 stale queued agent edits after human takeover**
   Once a human takeover record occurs at `(seq_h, human_input_at_ms, generation = g)`, no later agent record (`seq > seq_h`) from an older epoch (`generation < g`) or dispatched before or at takeover (`dispatched_at_ms <= human_input_at_ms`) may mutate the receiver (`receiver_text_after != receiver_text_before`). Every such record must carry verdict `preempted_by_human` or `refused_stale`.

3. **INV-3: 0 stuck modifier or button state after preemption**
   When an agent action is preempted (`verdict == "preempted_by_human"`) or when a human takeover boundary occurs, any modifier or button held by an agent must be cleared (`modifiers_down == []`) at or before the preemption boundary. No agent may retain non-empty `modifiers_down` after preemption.

4. **INV-4: Explicit sender-vs-receiver delta**
   Receiver text is ground truth; delivery must never be silently inferred from dispatch or confirmation status.
   - If an agent record mutates receiver text (`receiver_text_after != receiver_text_before`) while `sender_confirmed` is `false`, `sender_receiver_delta` must be a non-empty string (e.g. `"unconfirmed_edit"`).
   - If an agent record claims `sender_confirmed == true` and `verdict == "confirmed"` without receiver mutation (`receiver_text_after == receiver_text_before`) on a mutating action (`"type"`), `sender_receiver_delta` must be a non-empty string (e.g. `"confirmed_no_effect"`).
   - If an agent record has verdict `preempted_by_human` or `refused_stale`, `receiver_text_after` must equal `receiver_text_before`.

5. **INV-5: Explicit negative controls**
   Any verifier claiming to enforce this contract must be validated against known-bad negative control traces representing a driver that ignores preemption, leaks a held modifier, or hides an unconfirmed receiver edit. Every negative control must fail with the corresponding invariant violation; a verifier that passes any negative control is invalid.

## 5. Reference verifier

The CPU-only Python standard-library verifier lives at [tools/interruption_check.py](../tools/interruption_check.py) and its unit tests at [tests/test_interruption_contract.py](../tests/test_interruption_contract.py).

~~~bash
python3 -B -m unittest discover -s tests -v
~~~

The verifier exits `0` when a trace satisfies INV-1 through INV-4 and exits non-zero with a JSON report listing violated invariant codes otherwise.

## 6. Scope and non-claims

- This contract only covers a trace format and an offline CPU verifier for synthetic or harness-recorded desktop action streams.
- Passing it does not solve OS-level compositor routing, Wayland/X11/Win32/macOS input arbitration, kernel input preemption, IME composition, drag/drop, or clipboard isolation.
- It is model-agnostic and does not measure or claim real-world AI planning accuracy, task completion, or general desktop reliability.
- A passing verdict shows only that the recorded trace satisfied INV-1 through INV-4 and that the verifier rejected its negative controls under INV-5.
