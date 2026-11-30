#!/usr/bin/env python3
"""Regenerates the statistics in OVERVIEW.md (between the stats markers) from the sibling repositories.

Counts non-blank lines per language on each repository's origin/main (whatever branch is checked out), separating
tests and generated code, plus commit dates and counts. Run after every merge:

    scripts/overview-stats.py            # fetches, rewrites OVERVIEW.md in place
    scripts/overview-stats.py --check    # exit 1 if OVERVIEW.md is out of date (no changes written)
    scripts/overview-stats.py --no-fetch # use the refs already fetched

The repositories are expected next to this one: ../otter-server, ../otter-android, ../otter-desktop (missing ones
are skipped). Only numbers and dates are written; no paths, hosts or names leave the repositories.
"""
import collections
import datetime
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
OVERVIEW = os.path.join(HERE, "OVERVIEW.md")
BEGIN, END = "<!-- stats:begin -->", "<!-- stats:end -->"

REPOS = [  # (directory, shown name, what it is)
    ("otter-server", "otter-server", "Go node and admin tools"),
    ("otter-android", "otter-android", "Android app and shared engine"),
    ("otter-desktop", "otter-desktop", "desktop client"),
    (os.path.basename(HERE), "otter-docs", "design documents, specs and plans"),
]
LANG = {".go": "Go", ".kt": "Kotlin", ".kts": "Kotlin (Gradle scripts)", ".proto": "Protobuf", ".sh": "Shell",
        ".md": "Markdown", ".java": "Java", ".py": "Python", ".xml": "XML (resources)", ".sql": "SQL", ".toml": "TOML",
        ".yml": "YAML", ".yaml": "YAML", ".html": "HTML", ".js": "JavaScript", ".css": "CSS"}
CODE_LANGS = ("Kotlin", "Go", "Shell")  # the "application code" summary line


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, check=True).stdout


def ref(repo):
    for r in ("origin/main", "main"):
        if subprocess.run(["git", "-C", repo, "rev-parse", "--verify", "-q", r], capture_output=True).returncode == 0:
            return r
    raise SystemExit(f"{repo}: no main branch")


def is_test(path):
    return "/test/" in path or "/androidTest/" in path or "/testdata/" in path or path.endswith("_test.go") \
        or path.startswith("test/") or "/test/scripts" in path


def is_generated(path):
    return path.endswith(".pb.go") or ("/schemas/" in path and path.endswith(".json"))


def count(repo, r):
    """{lang: [code, tests]}, {lang: generated}"""
    paths = [p for p in git(repo, "ls-tree", "-r", "--name-only", r).split("\n") if p]
    wanted = [p for p in paths if os.path.splitext(p)[1] in LANG or is_generated(p)]
    lines, gen = collections.defaultdict(lambda: [0, 0]), collections.Counter()
    proc = subprocess.Popen(["git", "-C", repo, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    for p in wanted:
        proc.stdin.write(f"{r}:{p}\n".encode()); proc.stdin.flush()
        header = proc.stdout.readline().split()
        if len(header) < 3 or header[1] != b"blob":
            continue
        data = proc.stdout.read(int(header[2])); proc.stdout.read(1)
        n = sum(1 for line in data.decode("utf-8", "replace").splitlines() if line.strip())
        lang = LANG.get(os.path.splitext(p)[1], "JSON")
        if is_generated(p):
            gen[lang] += n
        else:
            lines[lang][1 if is_test(p) else 0] += n
    proc.stdin.close(); proc.wait()
    return lines, gen


def history(repo, r):
    days = [d for d in git(repo, "log", r, "--format=%ad", "--date=short").split("\n") if d]
    return {"first": min(days), "last": max(days), "commits": len(days), "days": set(days)}


def fmt(n):
    return f"{n:,}".replace(",", " ")


def render():
    out, total, all_days, hist_rows, commits = [], collections.defaultdict(lambda: [0, 0]), set(), [], 0
    for d, name, what in REPOS:
        repo = os.path.join(ROOT, d)
        if not os.path.isdir(os.path.join(repo, ".git")):
            continue
        r = ref(repo)
        lines, gen = count(repo, r)
        h = history(repo, r)
        all_days |= h["days"]; commits += h["commits"]
        hist_rows.append(f"| {name} | {h['first']} | {h['last']} | {fmt(h['commits'])} | {len(h['days'])} |")
        out += [f"### {name} — {what}", "", "| Language | Code | Tests | Total |", "|---|---:|---:|---:|"]
        c_sum = t_sum = 0
        for lang, (c, t) in sorted(lines.items(), key=lambda kv: -(kv[1][0] + kv[1][1])):
            out.append(f"| {lang} | {fmt(c)} | {fmt(t) if t else '—'} | {fmt(c + t)} |")
            c_sum += c; t_sum += t
            total[lang][0] += c; total[lang][1] += t
        out.append(f"| **Total** | **{fmt(c_sum)}** | **{fmt(t_sum)}** | **{fmt(c_sum + t_sum)}** |")
        for lang, n in gen.items():
            out.append(f"| *Generated {lang} (not counted)* | *{fmt(n)}* | | |")
        out.append("")
    out += ["### All repositories", "", "| Language | Code | Tests |", "|---|---:|---:|"]
    for lang, (c, t) in sorted(total.items(), key=lambda kv: -(kv[1][0] + kv[1][1])):
        out.append(f"| {lang} | {fmt(c)} | {fmt(t) if t else '—'} |")
    app = sum(total[l][0] for l in CODE_LANGS); tests = sum(total[l][1] for l in CODE_LANGS)
    out += ["", f"About **{fmt(round(app, -3))} lines of application code and {fmt(round(tests, -3))} lines of tests** "
            f"({', '.join(CODE_LANGS)}), plus {fmt(round(total['Markdown'][0], -3))} lines of documentation, specs and plans.", ""]
    first, last = min(all_days), max(all_days)
    span = (datetime.date.fromisoformat(last) - datetime.date.fromisoformat(first)).days + 1
    out += ["## Development time", "", "| Repository | First commit | Last commit | Commits | Days with commits |",
            "|---|---|---|---:|---:|", *hist_rows, "",
            f"From the first to the latest commit: **{span} calendar days** ({first} → {last}), of which "
            f"**{len(all_days)}** had commits; **{fmt(commits)} commits** in {len(hist_rows)} repositories."]
    return "\n".join(out), last


def main():
    check = "--check" in sys.argv
    if "--no-fetch" not in sys.argv:
        for d, _, _ in REPOS:
            repo = os.path.join(ROOT, d)
            if os.path.isdir(os.path.join(repo, ".git")):
                subprocess.run(["git", "-C", repo, "fetch", "-q", "origin"], check=False)
    body, last = render()
    text = open(OVERVIEW, encoding="utf-8").read()
    if BEGIN not in text or END not in text:
        raise SystemExit(f"OVERVIEW.md has no {BEGIN} … {END} markers")
    new = re.sub(re.escape(BEGIN) + ".*?" + re.escape(END), lambda _: f"{BEGIN}\n{body}\n{END}", text, flags=re.S)
    new = re.sub(r"\*State as of \d{4}-\d{2}-\d{2}\.\*", f"*State as of {last}.*", new)
    if new == text:
        print("OVERVIEW.md is up to date"); return
    if check:
        print("OVERVIEW.md is out of date"); sys.exit(1)
    open(OVERVIEW, "w", encoding="utf-8").write(new)
    print("OVERVIEW.md updated")


if __name__ == "__main__":
    main()
