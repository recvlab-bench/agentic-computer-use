# SPDX-License-Identifier: GPL-2.0-or-later
"""Release invariants. No desktop, cloud account or guest is used."""
import copy
from hashlib import sha256
import itertools
import json
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
import unittest

import html5lib
from jsonschema import Draft202012Validator
import yaml

from tools import cpu, pack, scorecard

ROOT = pack.ROOT
ASSETS = ROOT / "artifacts"
PINS = {
    "desktop-receiver-bench.tar": cpu.SHA,
    "demo.mp4": "4e37513a9802ef6e6cb9bc22e78f30454c0b93df8148a8aad0ee3c94ca6c140b",
}


class Packaging(unittest.TestCase):
    def test_asset_binding(self):
        for name, pin in PINS.items():
            self.assertEqual(sha256((ASSETS / name).read_bytes()).hexdigest(), pin)
        expected = "".join(f"{PINS[k]}  {k}\n" for k in sorted(PINS))
        self.assertEqual((ASSETS / "SHA256SUMS").read_text(), expected)

    def test_repeatable_pack_and_exact_contents(self):
        with tempfile.TemporaryDirectory() as work:
            a, b = [Path(work) / x for x in ("a", "b")]
            self.assertEqual(pack.package(a), pack.package(b))
            with self.assertRaises(FileExistsError):
                pack.package(a)
            path = pack.NAME + ".tar"
            self.assertEqual((a / path).read_bytes(), (b / path).read_bytes())
            with tarfile.open(a / path, "r:") as ar:
                self.assertEqual(ar.getnames(), [pack.NAME + "/" + n for n in pack.FILES])
                for name, info in zip(pack.FILES, ar, strict=True):
                    self.assertTrue(info.isfile())
                    self.assertEqual((info.uid, info.gid, info.uname, info.gname, info.mtime, info.mode),
                                     (0, 0, "", "", 0, 0o644))
                    self.assertEqual(ar.extractfile(info).read(), (ROOT / name).read_bytes())

    def test_links_and_unlisted_files(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / "unexpected.txt").write_text("outside")
            (root / "README.md").symlink_to(root / "unexpected.txt")
            with self.assertRaises(ValueError):
                pack.read_public(root, "README.md")
            self.assertNotIn("unexpected.txt", pack.FILES)
            self.assertEqual(len(pack.FILES), len(set(pack.FILES)))
            self.assertTrue(all(not Path(name).is_absolute() and ".." not in Path(name).parts
                                for name in pack.FILES))

    def test_incomplete_benchmark_rejected_before_unpack(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            bad = root / "bad.tar"
            bad.write_bytes(cpu.ARCHIVE.read_bytes()[:-1])
            with self.assertRaises(ValueError):
                cpu.unpack(bad, root)
            self.assertEqual(list(root.iterdir()), [bad])


class Viewer(unittest.TestCase):
    def setUp(self):
        self.raw = scorecard.DATA.read_bytes()
        self.data = json.loads(self.raw)
        schema = json.loads((ROOT / "tests/receipts.schema.json").read_bytes())
        Draft202012Validator.check_schema(schema)
        self.schema = Draft202012Validator(schema)

    def test_schema_and_case_denominators(self):
        self.schema.validate(self.data)
        k = self.data["kwin"]["trials"]
        self.assertEqual([x["primary_received"] for x in k], [182, 182, 159, 155])
        for r in k:
            self.assertEqual(r["passed"], r["cases"])
            self.assertEqual(r["cases"], 2 + r["gtk4"] + r["qt6"])
            self.assertEqual(r["primary_expected"], r["primary_received"])
            self.assertTrue(all(x > 0 for x in r["common_presses"]))
            self.assertTrue(r["pointer_equal"])
            self.assertEqual(r["pointer_changes"] + r["busy_delivered"] + r["shared_delivered"], 0)
        self.assertEqual(sum(r["cases"] for r in k), 24)
        self.assertEqual([r["edits"] for r in self.data["offscreen"]["trials"]], [219, 228, 226])

    def test_reject_modified_receipts(self):
        for key, value in (("primary_received", -1), ("pointer_equal", "yes"), ("extra", "text")):
            damaged = copy.deepcopy(self.data)
            damaged["kwin"]["trials"][0][key] = value
            self.assertFalse(self.schema.is_valid(damaged))
        changed = self.raw.replace(b'"pointer_changes": 0', b'"pointer_changes": 1', 1)
        self.assertTrue(self.schema.is_valid(json.loads(changed)))
        with self.assertRaises(ValueError):
            scorecard.render(changed)

    def test_offline_page_and_links(self):
        page = scorecard.render(self.raw)
        self.assertEqual(page.encode(), scorecard.PAGE.read_bytes())
        dom = html5lib.HTMLParser(strict=True, namespaceHTMLElements=False).parse(page)
        self.assertEqual(len(dom.findall(".//h1")), 1)
        self.assertEqual(len(dom.findall(".//tbody/tr")), 7)
        self.assertEqual(len(dom.findall(".//caption")), 2)
        self.assertIn("678 / 678", page)
        self.assertIn("24 / 24", page)
        ids = [e.attrib["id"] for e in dom.iter() if "id" in e.attrib]
        self.assertEqual(len(ids), len(set(ids)))
        for tag in dom.iter():
            self.assertNotIn(tag.tag, {"script", "iframe", "embed", "object", "link", "form"})
            self.assertFalse(any(k.startswith("on") for k in tag.attrib))
            if "src" in tag.attrib:
                self.assertEqual((tag.tag, tag.attrib["src"]), ("img", "help-moment.png"))
        self.assertNotRegex(page, r"(?i)@import|url\(")
        for link in dom.iter("a"):
            href = link.attrib["href"]
            if href.startswith("#"):
                self.assertIn(href[1:], ids)
            else:
                self.assertIn(href, {"receipts.json",
                                     "https://github.com/recvlab-bench/agentic-computer-use",
                                     "https://github.com/recvlab-bench/agentic-computer-use/blob/main/REPRODUCE.md",
                                     "https://github.com/recvlab-bench/agentic-computer-use#agents-that-help-each-other",
                                     "https://github.com/trycua/cua/issues/3506",
                                     "https://github.com/trycua/cua/pull/3507",
                                     "https://github.com/trycua/cua/issues/2194"})
        meta = {(m.attrib.get("property") or m.attrib.get("name")): m.attrib.get("content")
                for m in dom.iter("meta")}
        self.assertEqual(meta.get("og:image"), "https://recvlab-bench.github.io/agentic-computer-use/social-card.png")
        self.assertEqual(meta.get("twitter:card"), "summary_large_image")

    def test_readme_links_and_shell(self):
        for name in ("README.md", "LICENSE.md", "REPRODUCE.md",
                     "docs/interruption-contract.md", "docs/benchmarks.md",
                     "docs/notes/PURPOSE.md",
                     "docs/notes/IMAGINATION.md", "docs/notes/EXPERIMENTS-LOG.md"):
            doc_path = ROOT / name
            md = doc_path.read_text()
            for target in re.findall(r"\]\(([^)]+)\)", md):
                if target.startswith("https://") or target.startswith("#"):
                    continue
                rel_part = target.split("#", 1)[0]
                resolved = (doc_path.parent / rel_part).resolve().relative_to(ROOT.resolve()).as_posix()
                self.assertIn(resolved, pack.FILES)
            for block in re.findall(r"^~~~(?:bash|sh)\n(.*?)^~~~", md, re.M | re.S):
                subprocess.run(["bash", "-n"], input=block, text=True, check=True)


class Workload(unittest.TestCase):
    def test_matrix_has_every_combination_once(self):
        with tarfile.open(cpu.ARCHIVE) as ar:
            template = json.load(ar.extractfile("desktop-receiver-bench/meadow.json"))
            schema = json.load(ar.extractfile("desktop-receiver-bench/scenario.schema.json"))
        validator = Draft202012Validator(schema)
        samples = [cpu.scenario(template, i) for i in range(cpu.SIZE)]
        for sample in samples:
            validator.validate(sample)
        keys = {(tuple(map(tuple, r["slots"])), tuple(r["order"]), r["join"]) for r in samples}
        expected = set(itertools.product(itertools.permutations(map(tuple, template["slots"])),
                                         [("p1", "p2"), ("p2", "p1")], range(6, 11)))
        self.assertEqual(keys, expected)
        self.assertEqual(len(keys), 240)
        digest = sha256()
        for row in samples:
            raw = (json.dumps(row, separators=(",", ":"), sort_keys=True) + "\n").encode()
            digest.update((sha256(raw).hexdigest() + "\n").encode())
        sample = json.loads((ROOT / "results/cpu.json").read_bytes())
        self.assertEqual(sample["workload_sha256"], digest.hexdigest())
        self.assertEqual(sample["runner_sha256"], sha256(Path(cpu.__file__).read_bytes()).hexdigest())
        self.assertEqual(sample["archive_sha256"], cpu.SHA)
        self.assertEqual((sample["count"], sample["edits"], sample["clicks"],
                          sample["verifier_passes"]), (240, 52560, 240, 480))

    def test_out_of_bounds_and_overwrite_refused(self):
        for a, b in ((-1, 1), (0, 0), (0, 241), (239, 2), (True, 1), (1, 1.1)):
            with self.assertRaises(ValueError):
                cpu.batch(a, b)
        with tempfile.TemporaryDirectory() as existing:
            with self.assertRaises(FileExistsError):
                cpu.batch(0, 1, existing)


class Automation(unittest.TestCase):
    def test_manual_pages_and_read_only_ci(self):
        def workflow(name):
            path = ROOT / ".github/workflows" / (name + ".yml")
            spec = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
            self.assertEqual(spec["permissions"], {"contents": "read"})
            for job in spec["jobs"].values():
                for step in job["steps"]:
                    if "uses" in step:
                        self.assertRegex(step["uses"], r"^actions/[\w-]+@[0-9a-f]{40}$")
                    else:
                        subprocess.run(["bash", "-n"], input=step["run"], text=True, check=True)
            return spec
        checks, pages = workflow("checks"), workflow("pages")
        self.assertEqual(set(checks["jobs"]), {"checks"})
        self.assertEqual(set(pages["on"]), {"workflow_dispatch"})
        self.assertIn("default_branch", pages["jobs"]["build"]["if"])
        self.assertEqual(pages["jobs"]["deploy"]["needs"], "build")
        steps = pages["jobs"]["build"]["steps"]
        self.assertIn("cp docs/index.html docs/receipts.json docs/social-card.png docs/help-moment.png _site/", steps[-2]["run"])
        self.assertEqual(steps[-1]["with"], {"path": "_site"})
        self.assertEqual(sorted(p.name for p in (ROOT / "docs").iterdir()),
                         ["benchmarks.md", "help-moment.png", "index.html", "interruption-contract.md", "notes", "receipts.json", "social-card.png"])
        self.assertEqual(sorted(p.name for p in (ROOT / "docs/notes").iterdir()),
                         ["EXPERIMENTS-LOG.md", "IMAGINATION.md", "PURPOSE.md"])
        self.assertEqual(sorted(p.name for p in (ROOT / "media").iterdir()),
                         ["agents-help-each-other-poster.png", "agents-help-each-other-preview.gif",
                          "agents-help-each-other.mp4", "claude-and-gemini-poster.png", "claude-and-gemini.mp4",
                          "claude-stops-mid-word-preview.gif", "claude-stops-mid-word.mp4",
                          "preview.gif", "real-plasma-desktop-demo-4k.mp4",
                          "real-plasma-desktop-demo.mp4", "real-plasma-desktop-poster.png",
                          "teaser-preview.gif", "who-gets-to-type.mp4"])
        form = yaml.safe_load((ROOT / ".github/ISSUE_TEMPLATE/reproduction.yml").read_text())
        self.assertEqual(len(form["body"]), 5)


if __name__ == "__main__":
    unittest.main()
