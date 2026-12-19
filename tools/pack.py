# SPDX-License-Identifier: GPL-2.0-or-later
"""Build a normalized USTAR archive from the public file list only."""
import argparse
from hashlib import sha256
import io
from pathlib import Path
import stat
import tarfile

ROOT = Path(__file__).resolve().parents[1]
NAME = "agentic-computer-use"
FILES = tuple(sorted("""
.gitattributes .gitignore .github/ISSUE_TEMPLATE/reproduction.yml
.github/workflows/checks.yml .github/workflows/pages.yml
README.md COPYING LICENSE.md REPRODUCE.md
artifacts/demo.mp4 artifacts/desktop-receiver-bench.tar
artifacts/SHA256SUMS
docs/benchmarks.md docs/help-moment.png docs/index.html docs/interruption-contract.md docs/receipts.json docs/social-card.png
docs/notes/EXPERIMENTS-LOG.md docs/notes/IMAGINATION.md docs/notes/PURPOSE.md
media/agents-help-each-other-poster.png media/agents-help-each-other-preview.gif media/agents-help-each-other.mp4
media/claude-and-gemini-poster.png media/claude-and-gemini.mp4
media/claude-stops-mid-word-preview.gif media/claude-stops-mid-word.mp4
media/preview.gif media/real-plasma-desktop-demo-4k.mp4 media/real-plasma-desktop-demo.mp4
media/real-plasma-desktop-poster.png media/teaser-preview.gif media/who-gets-to-type.mp4
modal_cpu.py requirements-check.txt requirements-cpu.txt
tools/scorecard.py tools/scorecard.html.in tools/cpu.py tools/interruption_check.py tools/pack.py
tests/test_bundle.py tests/test_interruption_contract.py tests/receipts.schema.json results/cpu.json
benchmarks/paired-receiver/README.md benchmarks/paired-receiver/REPORT.md
benchmarks/paired-receiver/cases/PROTOCOL.md benchmarks/paired-receiver/cases/plan.csv
benchmarks/paired-receiver/src/__init__.py benchmarks/paired-receiver/src/__main__.py
benchmarks/paired-receiver/src/adapters.py benchmarks/paired-receiver/src/benchmark.py
benchmarks/paired-receiver/src/receiver.py benchmarks/paired-receiver/tests/test_benchmark.py
""".split()))


def read_public(root, name):
    item = root / name
    if item.resolve() != root.resolve() / name:
        raise ValueError(f"linked path {name}")
    info = item.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError(f"expected unlinked regular file {name}")
    return item.read_bytes()


def package(destination, root=ROOT):
    destination.mkdir(parents=True, exist_ok=False)
    path = destination / (NAME + ".tar")
    with tarfile.open(path, "x:", format=tarfile.USTAR_FORMAT) as stream:
        for name in FILES:
            content = read_public(root, name)
            entry = tarfile.TarInfo(NAME + "/" + name)
            entry.mode = 0o644
            entry.size = len(content)
            stream.addfile(entry, io.BytesIO(content))
    digest = sha256(path.read_bytes()).hexdigest()
    (destination / "SHA256SUMS").write_text(f"{digest}  {path.name}\n", encoding="ascii")
    return digest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new directory for archive and checksum")
    print(package(parser.parse_args().destination), NAME + ".tar")
