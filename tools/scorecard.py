# SPDX-License-Identifier: GPL-2.0-or-later
"""Build a self-contained, script-free view of the archived measurements."""
import argparse
import hashlib
from html import escape
import json
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/receipts.json"
PAGE = ROOT / "docs/index.html"
PIN = "397df1b552c88f88525ebae04432734a8c48ffb01c6c57d2dfb39124a3b31bb4"


def table(caption, headings, rows):
    heads = "".join(f'<th scope="col">{escape(h)}</th>' for h in headings)
    body = []
    for name, *values in rows:
        cells = "".join(
            f'<td data-label="{escape(h)}">{escape(str(value))}</td>'
            for h, value in zip(headings[1:], values, strict=True))
        body.append(f'<tr><th scope="row">{escape(name)}</th>{cells}</tr>')
    return (f'<div class="scroll" tabindex="0" role="region" aria-label="{escape(caption)}">'
            f'<table><caption class="sr">{escape(caption)}</caption><thead><tr>{heads}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')


def render(raw):
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("unrecognized receipt version, check the evidence before changing the pin")
    data = json.loads(raw)
    k, off = data["kwin"], data["offscreen"]
    trials, samples = k["trials"], off["trials"]

    def total(field):
        return sum(t[field] for t in trials)

    groups = [("Scenes", len(trials)), ("Shared client", len(trials)),
              ("GTK 4 takeover", total("gtk4")), ("Qt 6 takeover", total("qt6"))]
    strip = "".join(f'<i class="g{i}"></i>' * n for i, (_, n) in enumerate(groups))
    key = "".join(f'<li><span class="g{i}"></span>{label} <b>{n}</b></li>'
                  for i, (label, n) in enumerate(groups))
    primary = table("Four scene intervals in the patched guest",
                    ["Scene", "Primary chars", "P1 ↔ P2 switches", "Overlap", "Busy / delivered", "Pointer changes"],
                    [[r["label"], f'{r["primary_received"]} / {r["primary_expected"]}', r["switches"],
                      f'{r["overlap_ms"]/1000:.3f} s', f'{r["busy"]} / {r["busy_delivered"]}',
                      r["pointer_changes"]] for r in trials])
    secondary = table("Qt toolkit observations", ["Scenario", "Edits", "Clicks", "Primary chars",
                      "Sentinel chars", "Stable pairs", "Move detected"],
                      [[r["label"], r["edits"], r["clicks"], r["primary"], r["sentinel"],
                        f'{r["stable_pairs"]} / 3', "Yes" if r["move_detected"] else "No"] for r in samples])
    lead = min(trials, key=lambda x: x["last_primary_minus_grant_us"])
    return Template((ROOT / "tools/scorecard.html.in").read_text()).substitute(
        strip=strip, key=key, passed=total("passed"), cases=total("cases"),
        characters=total("primary_received"), expected=total("primary_expected"),
        scenes=len(trials), busy=total("busy"), leaks=total("busy_delivered"),
        shared=sum(sum(r["shared_busy"]) for r in trials), lost=total("shared_delivered"),
        takeovers=total("gtk4")+total("qt6"), old=total("old_keys"), held=total("held_keys"),
        equal=sum(t["pointer_equal"] for t in trials), changes=total("pointer_changes"),
        primary=primary, secondary=secondary, lead=escape(lead["label"]),
        gap=f'{-lead["last_primary_minus_grant_us"]/1e6:.6f}',
        cli=k["guest_rejections"], tamper=k["altered_rejections"], intact=k["intact_passes"],
        prechecks=k["precheck_failures"], suite=off["passed"], failed=off["failed"],
        skipped=off["skipped"], crossed=off["crossed_rejected"], missing=off["missing_rejected"],
        unknown=sum(t["outcomes"]["unknown"] for t in samples),
        partial=sum(t["outcomes"]["partial"] for t in samples),
        duplicates=sum(t["outcomes"]["duplicate"] for t in samples), pin=PIN[:12])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="reject a stale generated file")
    options = parser.parse_args()
    output = render(DATA.read_bytes()).encode()
    if options.check:
        if PAGE.read_bytes() != output:
            raise SystemExit("scorecard is stale")
    else:
        PAGE.write_bytes(output)
    print("scorecard", hashlib.sha256(output).hexdigest())
