#!/usr/bin/env python3
"""Static size of what a Coding lead reads at start: v6.11 against this candidate.

Counts bytes of files, nothing else. It is NOT a measure of token use or cost: a byte is not a token, a
model may read more or fewer files than listed, and an invoked skill body is loaded later and is not counted.

  before: START_HERE.md, CORE_RULES.md, PLAYBOOK.md, one ROUTES file, TEMPLATES/CLAUDE.md, TEMPLATES/AGENTS.md,
          AGENTS/lead.md, all from the released playbook.
  after:  this candidate's TEMPLATES/CLAUDE.md, the released TEMPLATES/AGENTS.md, and the name and description
          of every skill (an upper bound: a skill that only a person may start is counted too).

Usage: python3 -I tools/context_budget.py [--playbook DIR] [--candidate DIR] [--route NAME] [--json]
Exit: 0 counted, 2 a file is missing or unreadable, or a skill has no valid frontmatter.
Python 3.9 or later, standard library only. It reads files and runs no subprocess.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROUTES = ("NEW_SOFT", "EXISTING_SOFT", "CONFIG_AS_CODE")
BEFORE_FIXED = ("START_HERE.md", "CORE_RULES.md", "PLAYBOOK.md", "TEMPLATES/CLAUDE.md", "TEMPLATES/AGENTS.md", "AGENTS/lead.md")


class BudgetError(Exception):
    pass


def parse_frontmatter(text: str) -> dict:
    """Flat 'key: value' lines between the first two '---' lines; a key with no value may be followed by '  - item' lines.
    Raises BudgetError when it is not that."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        raise BudgetError("no frontmatter")
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        raise BudgetError("frontmatter is not closed")
    out = {}
    last_list = None
    for n, line in enumerate(lines[1:end], 2):
        if not line.strip():
            continue
        if line.startswith((" ", "\t")):
            item = line.strip()
            if last_list is None or not item.startswith("- ") or not item[2:].strip():
                raise BudgetError(f"frontmatter line {n} is not a list item of the key above")
            last_list.append(item[2:].strip())
            continue
        key, sep, value = line.partition(":")
        if not sep or not key.strip() or key != key.strip() or key in out:
            raise BudgetError(f"frontmatter line {n} is not a unique 'key: value'")
        value = value.strip()
        if value == "":
            out[key] = last_list = []
        else:
            out[key] = value
            last_list = None
    return out


def size(path: Path) -> int:
    try:
        return len(path.read_bytes())
    except OSError as exc:
        raise BudgetError(f"cannot read {path}: {exc.strerror or exc}")


def skill_entries(skills_dir: Path) -> list:
    """(name, description bytes of 'name: description') for every skill folder, sorted by name."""
    out = []
    folders = sorted(p for p in skills_dir.iterdir() if p.is_dir()) if skills_dir.is_dir() else []
    if not folders:
        raise BudgetError(f"no skill folders in {skills_dir}")
    for folder in folders:
        meta = parse_frontmatter(folder.joinpath("SKILL.md").read_text(encoding="utf-8")) if folder.joinpath("SKILL.md").is_file() else None
        if meta is None:
            raise BudgetError(f"{folder.name} has no SKILL.md")
        if not isinstance(meta.get("name"), str) or not isinstance(meta.get("description"), str) or not meta["name"] or not meta["description"]:
            raise BudgetError(f"{folder.name} lacks name or description")
        out.append((meta["name"], len(f"{meta['name']}: {meta['description']}\n".encode("utf-8"))))
    return out


def budget(playbook: Path, candidate: Path, route: str) -> dict:
    if route not in ROUTES:
        raise BudgetError(f"route must be one of {', '.join(ROUTES)}")
    before_files = {rel: size(playbook / rel) for rel in BEFORE_FIXED}
    before_files[f"ROUTES/{route}.md"] = size(playbook / "ROUTES" / f"{route}.md")
    skills = skill_entries(candidate / "SKILLS")
    after_files = {
        "candidate TEMPLATES/CLAUDE.md": size(candidate / "TEMPLATES" / "CLAUDE.md"),
        "TEMPLATES/AGENTS.md": size(playbook / "TEMPLATES" / "AGENTS.md"),
        "skill names and descriptions": sum(n for _, n in skills),
    }
    return {
        "kind": "static file size in bytes; not token use, not measured consumption",
        "self_attested_only": True,
        "route": route,
        "before_files": before_files,
        "before_bytes": sum(before_files.values()),
        "after_files": after_files,
        "after_bytes": sum(after_files.values()),
        "skills_counted": len(skills),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--playbook", type=Path, default=HERE.parent.parent / "coding")
    ap.add_argument("--candidate", type=Path, default=HERE.parent)
    ap.add_argument("--route", default="NEW_SOFT")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        result = budget(args.playbook, args.candidate, args.route)
    except (BudgetError, OSError, UnicodeDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Static size in bytes, route {result['route']} (not token use):")
        for label, files in (("before (v6.11)", result["before_files"]), ("after (candidate)", result["after_files"])):
            print(f"  {label}")
            for name, n in files.items():
                print(f"    {n:>7}  {name}")
        print(f"  before total {result['before_bytes']}, after total {result['after_bytes']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
