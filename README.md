# Agentic Computer Use

**AI agents that work on your Linux desktop while you keep using it.**

Most AI agents take over your mouse, so you wait until they finish. Here, each agent has its own cursor and works beside you in ordinary apps. When you need a window, move into it. The agent there stops, even in the middle of a word.

[![Claude types a list into a spreadsheet, stops at "Grocer" when a white cursor enters the window, and goes on after it leaves.](media/claude-stops-mid-word-preview.gif)](media/claude-stops-mid-word.mp4)

Claude Sonnet 5.5 in real time. The white cursor is a script that stands in for a person. **[Watch it in full quality (13 seconds)](media/claude-stops-mid-word.mp4)**

- **Ordinary apps, unchanged.** In this demo, Claude works from a picture of the screen, with its own pointer and keyboard. It uses no plugin, app API or accessibility support.
- **Several agents at once.** Each one has its own window and its own cursor.
- **You come first.** An agent stops when you enter its window, and the others can carry on.

## When can I try it?

I plan to release a first version in January 2027, with one agent, for KDE Plasma. To hear about it, choose **Watch → Custom → Releases** at the top of this page.

Are you building computer use for Linux, or do you want this on your desktop or in your product? [Open an issue](https://github.com/recvlab-bench/agentic-computer-use/issues/new) and tell me what you need.

## Claude and Gemini on one desktop

[![A Linux desktop with four windows. Claude's orange cursor is in a budget spreadsheet, Gemini's blue cursor is on a chess board, and a letter is being typed in a third window.](media/claude-and-gemini-poster.png)](media/claude-and-gemini.mp4)

**[Watch the video (57 seconds)](media/claude-and-gemini.mp4)**

Claude Sonnet 5.5 (orange) fills in a budget. Gemini 4 Neon (blue) plays two chess moves. When the white cursor enters the spreadsheet, only Claude stops. It waits, looks at the sheet again and finishes.

The two models choose every action of their own cursors. The white cursor is a script that stands in for a person. Recorded in a virtual machine with a modified KWin 6.8.4, in real time, without cuts.

## Agents that help each other

[![Agent 1 is drawing a clock and asks: What color for the second hand? Agent 2, playing chess in another window, answers: I think red would look good.](media/agents-help-each-other-preview.gif)](media/agents-help-each-other.mp4)

**[Watch the video (26 seconds)](media/agents-help-each-other.mp4)**

- **Orange cursor, Agent 1:** draws a clock, then gets stuck on a color and asks for help.
- **Green cursor, Agent 2:** leaves its chess game, picks red for Agent 1, and goes back to play its next move.
- **White cursor:** keeps filling in a picnic budget the whole time.

## Three cursors, one desktop

[![Three cursors work at once on one Linux desktop: white writes code, orange fills in a web page, green edits a spreadsheet.](media/teaser-preview.gif)](media/real-plasma-desktop-demo.mp4)

**[Watch the video (23 seconds)](media/real-plasma-desktop-demo.mp4)** · [4K](media/real-plasma-desktop-demo-4k.mp4)

- **White cursor:** writes code and never loses its place.
- **Orange cursor, Agent 1:** ticks boxes, types in several languages and posts a comment on a web page.
- **Green cursor, Agent 2:** fills in a spreadsheet and drags the window across the screen.
- **Then the white cursor clicks into the spreadsheet.** Agent 2 stops in the middle of a word and hands it over.

## What doesn't work yet

An agent can open a dialog that takes your keyboard focus. In one run, Claude pressed Ctrl+O while a script was typing a letter in another window, and part of the letter ended up in the file dialog. I want to fix this before the first release.

Older X11 apps are not supported yet.

Read more: [Purpose](docs/notes/PURPOSE.md) · [What could this become?](docs/notes/IMAGINATION.md) · [Experiments log](docs/notes/EXPERIMENTS-LOG.md)

## Open safety tests you can run today

Small tests on made-up text. Each one asks a plain question.

- The lost reply. The computer says it typed two letters. The box shows three. Should the agent try again? [Work it out](docs/benchmarks.md#would-you-retry-the-last-two-letters) or [open the scorecard](https://recvlab-bench.github.io/agentic-computer-use/).
- Look before you decide. In 40 made-up cases, an agent that checks the box once before deciding ends with the exact text in 28 of 28 fields. Without the check it gets 20 of 28. The simulated user's 12 edits are all kept, and the right call is made in all 80 runs. Three deliberately bad agents are caught: one retries blindly, one keeps typing after you take over, one leaves a key held down. [Report](benchmarks/paired-receiver/REPORT.md)
- Taking over. [Five pass/fail rules](docs/interruption-contract.md) and a [checker](tools/interruption_check.py) for what must happen when you click into an agent's window. Logs of bad behavior must fail.

More details are in [docs/benchmarks.md](docs/benchmarks.md).

## Run the tests

You need Linux x86-64, CPython 3.14 and the libraries listed in [REPRODUCE.md](REPRODUCE.md). Start at the repository root.

~~~bash
set -eu
(cd artifacts && sha256sum --strict -c SHA256SUMS)
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --only-binary=:all: --no-deps --require-hashes -r requirements-cpu.txt
python -B tools/cpu.py --count 2 --keep runs/first
~~~

Expect `438` typed edits, `2` clicks and `4` passing checks. No desktop session, account or AI model is needed.

## Contribute

Maintained by recvlab-bench. [Run more cases](REPRODUCE.md#cpu-workload) or [report a result](https://github.com/recvlab-bench/agentic-computer-use/issues/new?template=reproduction.yml). A case number and the first unexpected count are enough.

## License

Code and docs are GPL-2.0-or-later. Media is CC BY 4.0. See [source and media terms](LICENSE.md).
