#!/usr/bin/env python3
"""Validate every plugin skill (stdlib only).

Checks each plugins/*/skills/*/SKILL.md:
  - frontmatter has a non-empty `name` and `description`
  - every relative markdown link and every backticked reference/, references/
    or scripts/ path resolves (relative to the skill dir or the plugin dir)

Usage: python3 scripts/check-plugins.py [repo_root]   Exit 1 on any problem.
"""
import re
import sys
from pathlib import Path

# Runtime files created by the tool itself, not shipped in the repo.
ALLOW = {("site-clone-parity", "references/lock.json")}

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
TICK_RE = re.compile(r"`((?:reference|references|scripts)/[^`\s]+)`")


def frontmatter(text):
    m = re.match(r"---\r?\n(.*?)\r?\n---", text, re.S)
    if not m:
        return None
    fields, key = {}, None
    for line in m.group(1).splitlines():
        if line.startswith((" ", "\t")):
            if key:  # continuation of a folded, literal or plain multi-line value
                fields[key] = f"{fields[key]} {line.strip()}".strip()
            continue
        k, sep, v = line.partition(":")
        if sep:
            key, v = k.strip(), v.strip()
            # A bare block indicator (`>`, `|-`) or empty quotes is not a value.
            fields[key] = "" if re.fullmatch(r"[>|][0-9+-]{0,2}|\"\"|''", v) else v
    return fields


def check_skill(skill_md):
    errors = []
    skill_dir = skill_md.parent
    plugin = skill_md.parents[2].name
    text = skill_md.read_text(encoding="utf-8")
    fm = frontmatter(text)
    if fm is None:
        return [f"{skill_md}: no frontmatter"]
    for key in ("name", "description"):
        if not fm.get(key):
            errors.append(f"{skill_md}: frontmatter missing `{key}`")
    # Skip code samples, keep line numbers. A fence starts a line; ``` inside prose is not one.
    body = re.sub(r"^[ \t>]*```.*?^[ \t>]*```", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S | re.M)
    refs = []
    for n, line in enumerate(body.splitlines(), 1):
        for m in LINK_RE.finditer(line):
            t = m.group(1).split("#")[0]
            if t and not re.match(r"[a-z][a-z0-9+.-]*:|/", t):
                refs.append((n, t))
        refs += [(n, m.group(1)) for m in TICK_RE.finditer(line)]
    for n, ref in refs:
        if (plugin, ref) in ALLOW:
            continue
        path = ref.rstrip("/")
        if not ((skill_dir / path).exists() or (skill_md.parents[2] / path).exists()):
            errors.append(f"{skill_md}: dangling reference `{ref}` (line {n})")
    return errors


def main(argv):
    root = Path(argv[1] if len(argv) > 1 else Path(__file__).resolve().parent.parent)
    skills = sorted(root.glob("plugins/*/skills/*/SKILL.md"))
    errors = [e for s in skills for e in check_skill(s)]
    for e in errors:
        print(e)
    print(f"checked {len(skills)} skills, {len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
