# Agentic Computer Use

**AI agents that work on your Linux desktop while you keep using it.**

Most AI agents take over your mouse, so you wait until they finish. Here, each agent has its own cursor and works beside you in ordinary apps. When you need a window, move into it. The agent there stops, even in the middle of a word.

[![A Linux desktop with three windows. Gemini's blue cursor fills in a picnic budget, Claude's orange cursor paints a house, and a letter is typed in the third window.](media/gemini-and-claude-together-poster.png)](media/gemini-and-claude-together.mp4)

Gemini and Claude work in two Linux apps while a letter is typed in a third. Real time, no cuts. **[Watch the video (57 seconds)](media/gemini-and-claude-together.mp4)**

- **Ordinary apps, unchanged.** Each agent has its own pointer and keyboard.
- **Several agents at once.** Each one has its own window and its own cursor.
- **You come first.** An agent stops when you enter its window, and the others can carry on.

## Agents that help each other

[![Agent 1 is drawing a clock and asks: What color for the second hand? Agent 2, playing chess in another window, answers: I think red would look good.](media/agents-help-each-other-preview.gif)](media/agents-help-each-other.mp4)

**[Watch the video (26 seconds)](media/agents-help-each-other.mp4)**

- **Orange cursor, Agent 1:** draws a clock, then gets stuck on a color and asks for help.
- **Green cursor, Agent 2:** leaves its chess game, picks red for Agent 1, and goes back to play its next move.
- **White cursor:** keeps filling in a picnic budget the whole time.

## When can I try it?

I plan to release a first version in January 2027, with one agent, for KDE Plasma. To hear about it, choose **Watch → Custom → Releases** at the top of this page.

Are you building computer use for Linux, or do you want this on your desktop or in your product? [Open an issue](https://github.com/recvlab-bench/agentic-computer-use/issues/new) and tell me what you need.

## Three cursors, one desktop

[![Three cursors work at once on one Linux desktop: white writes code, orange fills in a web page, green edits a spreadsheet.](media/teaser-preview.gif)](media/real-plasma-desktop-demo.mp4)

**[Watch the video (23 seconds)](media/real-plasma-desktop-demo.mp4)** · [4K](media/real-plasma-desktop-demo-4k.mp4)

- **White cursor:** writes code and never loses its place.
- **Orange cursor, Agent 1:** ticks boxes, types in several languages and posts a comment on a web page.
- **Green cursor, Agent 2:** fills in a spreadsheet and drags the window across the screen.
- **Then the white cursor clicks into the spreadsheet.** Agent 2 stops in the middle of a word and hands it over.

## What doesn't work yet

An agent can open a dialog that takes your keyboard focus. I want to fix this before the first release.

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
