# Benchmarks and experiments

This page has the longer write-ups behind the [README](../README.md). The tests are small. They run offline on a CPU, on made-up text, with their results checked in. Each number links to a receipt or to the [reproduction guide](../REPRODUCE.md).

## Paired field-read benchmark (40 cases)

What should an agent do when a reply is lost? It asks for `wxyz`, gets confirmation for `wx`, then times out. The field may already hold `wxy` or `wxyz`. Sending `yz` again can corrupt it. Stopping can leave the job unfinished.

[benchmarks/paired-receiver/](../benchmarks/paired-receiver/README.md) runs the same decision twice across 40 frozen made-up cases: once without looking at the field, once after one independent look at it. It uses plain Python or a PySide6 offscreen `QLineEdit`. In the [report](../benchmarks/paired-receiver/REPORT.md), exact target text goes from `20/28` fields without the look to `28/28` with it. All `12/12` edits typed by the simulated user survive, and all `80/80` runs of the reference agent pass. The three built-in bad agents (`naive-retry`, `ignore-preemption`, `stuck-modifier`) are rejected.

## Taking over (`interruption-trace/1`)

A fast agent can delay your input, keep editing after you take over, or leave a modifier key held down. [interruption-contract.md](interruption-contract.md) describes a log format for recording a takeover, the steps an agent goes through when you step in, and five pass/fail checks (INV-1 to INV-5). [tools/interruption_check.py](../tools/interruption_check.py) runs the checks offline, and [tests/test_interruption_contract.py](../tests/test_interruption_contract.py) makes sure known-bad logs fail.

## Would you retry the last two letters?

Try this one yourself. A script tries to type `wxyz` in a Qt text box. It gets confirmation for `wx`, then the next reply goes missing. What is in the box?

<details>
<summary><strong>Reveal the text box</strong> · Qt offscreen, case 000</summary>

**`wxy`**. The box had already accepted `y` when the test dropped its reply. The script stopped before `z`.

Appending `yz` now would give `wxyyz`. In the actual test, the script repeated the original request with the same ID. The test router flagged it as a duplicate and left the box at `wxy`, so no extra edit landed and the final `z` was still missing.

| Recorded event | Sender confirmed | Text in the box |
| --- | --- | --- |
| Reply lost after the first key of `abcd` | Nothing | `a` |
| Reply lost after the third key of `wxyz` | `wx` | `wxy` |

Both examples use synthetic text in PySide6. The test drops replies on purpose and measures the gap between what the sender knows and what the app received. No AI model runs here.

[Check events 1520–1551 in case 000](../REPRODUCE.md#inspect-one-case-independently) · [Report a result or setup blocker](https://github.com/recvlab-bench/agentic-computer-use/issues/new?template=reproduction.yml)

</details>

[Open the offline scorecard](https://recvlab-bench.github.io/agentic-computer-use/) · [See the Cua reference](#external-references)

## Who gets to type?

What happens when two writers want the same window? An earlier archived experiment puts three scripted writers and a simulated user on one **patched KWin 6.8.4** desktop. Watch the second field.

**[Who gets to type? (24-second edit)](../media/who-gets-to-type.mp4)**

![In a patched KWin VM, Writer 02’s refused input leaves the second field empty. After a fresh request, “new grant” appears there while the simulated user keeps typing.](../media/preview.gif)

The second field stays empty when the guest refuses Writer 02’s click and keystroke. After Writer 01 lets go, Writer 02 makes a fresh request and types `new grant`. The first line stays intact.

Cropped, captioned and replayed from the [original recording](../artifacts/demo.mp4) by recvlab-bench · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (scripted writers, simulated user, modified guest, edited replay).

[Offline scorecard](index.html) · [Receipt data](receipts.json) · [Silent guest demo, 47 s](../artifacts/demo.mp4) · [Reproduction guide](../REPRODUCE.md)

Open `docs/index.html` in a browser after downloading the repository. The tables work without JavaScript or a network. The film shows the first default scene, including the late join and fresh grant. It leaves out the pointer and the companion cases.

## What the experiments found

Three questions from the Cua project, and what the tests recorded for each.

| Cua question | Recorded result | What remains open |
| --- | --- | --- |
| [#3506 · Target delivery](https://github.com/trycua/cua/issues/3506) | In four patched guest scenes, the primary receiver got 678/678 characters in order. All eight competing actions received busy replies and none reached the receiver. A fresh grant enabled the second field after release. | Binding a production action to a selected target through a supported API, including restarts and geometry changes. |
| [PR #3507 · Safety contract](https://github.com/trycua/cua/pull/3507) | In each of three Qt examples the router reported one unknown and one partial result after injected acknowledgement losses. Two duplicate requests produced no further edits. | Cua’s orchestration and focus-takeover experiment uses a different stack. No upstream driver, fallback or transport implementation was tested here. |
| [#2194 · Pointer evidence](https://github.com/trycua/cua/issues/2194) | In four guest scene intervals the compositor logged matching pointer endpoints and zero position or shape changes. In separate Qt trials a movement control changed position while paired reads around the targeted actions matched. | The Qt control checks the offscreen platform only. Paired samples miss motion that returns between reads. No portable Wayland or physical pointer guarantee follows. |

These are independent experiments related to the proposals. They do not resolve any Cua issue.

**Guest lab v0.1** recorded 24/24 cases across two default runs and two private variants, covering four scenes, four shared-client tests and sixteen primary takeovers. No stale writer keys arrived after those takeovers, and only one writer held a client at a time. In the scenes, three scripted writers and a simulated primary user occupied four separate Qt Wayland clients, with the third window already open when its writer joined.

**Qt offscreen** passed 55 checks with zero failed and zero skipped in the archived suite, which includes deliberate refusals. The [local CPU run](../results/cpu.json) separately covered 240 distinct configurations and 480 verifier calls. Its 52,560 edits and 240 clicks are repeated synthetic work.

## External references

In [trycua/cua PR #3507](https://github.com/trycua/cua/pull/3507#issuecomment-7686824026), [commit 0759abe4](https://github.com/trycua/cua/blob/0759abe48ec1352a78e2a78f0970b498de452572/rfcs/3506/validation-2026-12-14/README.md#L128-L133) credits this project's Qt token model for the idea of recording the confirmed prefix separately from the field's final text.
