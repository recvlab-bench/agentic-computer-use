# Experiments log

The tests and videos in this repository, with their numbers and where to check them. Every number links to a file you can open or rerun.

## Tests

| Test | What it asks | Numbers | Check it |
| --- | --- | --- | --- |
| Paired field-read test (40 cases) | An agent loses a reply while typing. Does it get the text right if it looks at the box first? Made-up text, plain Python or an offscreen Qt text box. | Exact text in `20/28` fields without a look, `28/28` with one. `12/12` edits from the simulated user kept. `80/80` runs pass. Three bad agents rejected (`32/32`, `24/24`, `12/12`, `32/32`). | [Report](../../benchmarks/paired-receiver/REPORT.md) · [README](../../benchmarks/paired-receiver/README.md) |
| Takeover rules (`interruption-trace/1`) | Five pass/fail checks on a written log: your input is not held back, no agent edit lands after you take over, no key stays held, the sender-receiver gap is stated, and bad logs are caught. | `0` ms hold, `0` stale edits, `0` stuck keys. One good log accepted, all four known-bad logs rejected. | [Rules and checker](../interruption-contract.md#5-reference-verifier) |
| Lost-reply tests in an offscreen Qt text box (240 setups) | Replies are dropped on purpose and requests are repeated. What ends up in the box? Linux x86-64, one isolated process. | Archived suite: `55` passed, `0` failed, `0` skipped. Local run: `240` setups, `52,560` made-up edits, `240` clicks, `480` checks. | [Receipts](../receipts.json) · [cpu.json](../../results/cpu.json) · [REPRODUCE.md](../../REPRODUCE.md#cpu-workload) |
| Guest lab v0.1 (4 scenes, 24 cases) | Three scripted writers and one simulated user in four Qt and GTK windows on a modified KWin 6.8.4 guest. Two default runs and two summarized earlier variants. | `24/24` cases. `678/678` characters of the simulated user in order. `8` competing actions refused, `0` delivered. `0` pointer changes logged. | [Receipts](../receipts.json) · [Scorecard](../index.html) |

## Videos

| Video | What you see |
| --- | --- |
| Agents that help each other (26 s, 1080p) | The white cursor fills in a picnic budget in LibreOffice Calc. Agent 1 draws a clock in KolourPaint and asks for a color for the second hand. Agent 2 leaves a game in a desktop chess app, clicks red in the palette and returns to make its next move. Agent 1 then draws the red second hand. |
| Three cursors, one desktop (23 s, 1080p and 4K) | The white cursor writes Python in Kate. The orange cursor, Agent 1, ticks checkboxes in Firefox, types `ażółć 日本語 ✓` and posts a comment on a local issue tracker. The green cursor, Agent 2, fills rows in LibreOffice Calc and drags the window across the screen by its titlebar. Then the white cursor clicks into Calc, Agent 2 stops mid-word, and the white cursor writes a note in the next row. |
| Who gets to type? (24 s edit and GIF) | A cropped, captioned edit of the archived v0.1 guest recording (`artifacts/demo.mp4`) with three scripted writers and a simulated user. Competing input is refused on a busy window, then a fresh grant writes `new grant`. |
