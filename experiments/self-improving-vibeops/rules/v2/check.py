"""Every sentence of the request must be linked to a test that passed.

Sees the request the agent was given, its workspace and its own test results. Never the hidden tests.
"""
import re
import xml.etree.ElementTree as ET
from pathlib import Path

NAME = "Every sentence of the request is linked to a passing test"


def slug(s: str) -> str:
    return re.sub(r"[\W_]", "", s.lower())


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])[)*_]*\s+|\n+", text)
    return [p.strip() for p in parts if len(re.findall(r"\w+", p)) >= 4]


def blocks(text: str) -> list[tuple[str, list[str]]]:
    """(quote, items under it) for each block."""
    out, quoting = [], False
    for line in text.splitlines():
        line = line.strip()
        if line.startswith(">"):
            if not quoting:
                out.append(["", []])
            out[-1][0] += line[1:] + "\n"
            quoting = True
        elif line:
            quoting = False
            if out and re.match(r"[-*] ", line):
                out[-1][1].append(line[2:].strip())
        elif quoting:
            quoting = False
    return [(q, items) for q, items in out]


def passed_tests(root: Path) -> set[str]:
    names = set()
    report = root / "tmp/own.xml"
    if report.exists():
        for case in ET.parse(report).getroot().iter("testcase"):
            if all(case.find(k) is None for k in ("failure", "error", "skipped")):
                names.add(slug(case.get("name").split("[")[0]).removeprefix("test"))
    return names


def test_key(item: str) -> str:
    item = item.strip("`* ").split("::")[-1].split("[")[0]
    item = re.sub(r"^(scenario( outline)?|example):\s*", "", item, flags=re.I)
    return slug(item).removeprefix("test")


def check(root: Path, request: str) -> tuple[str, str]:
    """The check's name and what is wrong ("" if nothing)."""
    files = sorted((root / "app/specs").glob("*-request.md"))
    if not files:
        return NAME, "No specs/[feature]-request.md was written. See AGENTS.md, section 6, step 6."
    found = [b for f in files for b in blocks(f.read_text(errors="replace"))]
    wanted = {slug(s): s for s in sentences(request)}
    passed, linked, problems = passed_tests(root), set(), []
    lumped, unknown = [], []
    for quote, items in found:
        q = slug(quote)
        here = [k for k in wanted if k in q]
        if len(here) > 2:
            lumped.append(quote.strip()[:80])
            continue
        if any(re.match(r"no rule\s*:\s*\S", i, re.I) for i in items):
            linked.update(here)
            continue
        bad = [i for i in items if test_key(i) not in passed]
        unknown += bad
        if len(items) > len(bad):
            linked.update(here)
    missing = [s for k, s in wanted.items() if k not in linked]
    if missing:
        problems.append(f"{len(missing)} of {len(wanted)} sentences of the request are not quoted word for "
                        "word with a passing test under them:\n" + "\n".join(f"- {s}" for s in missing[:15]))
    if lumped:
        problems.append("Blocks that quote several sentences at once; give each its own block:\n"
                        + "\n".join(f"- {s}…" for s in lumped[:10]))
    if unknown:
        problems.append("Named, but no test of this name passed:\n"
                        + "\n".join(f"- {s[:120]}" for s in sorted(set(unknown))[:15]))
    return NAME, "\n\n".join(problems)
