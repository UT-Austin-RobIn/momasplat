#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Every `momasplat ...` command the documentation shows, checked against the real parser.

Documentation drifts away from a CLI silently: the command keeps working, the page keeps
rendering, and the first person to notice is a reader following it. This walks every fenced
`momasplat ...` line in the docs and asks the argument parser whether that command and those
flags exist.

It checks flag values as well as flag names, because the defect that prompted it was a real
flag with an impossible value: the quickstart and `notes/reproduce.md` both told a reader to
pass their own reconstruction config as `--domain`, which the generation commands reject --
`--domain` is `sim` or `real`, and the reader's own tree is the `--variant`.

It checks the reverse direction too -- every command the CLI offers has to appear in `docs/`,
so a command added to the parser and never documented is caught here rather than by its absence
being noticed. And it checks the count `docs/pipeline.md` opens with, because a number written
out in prose is exactly the kind of claim that rots silently (it said "Ten" at twelve commands).

It also checks `install.py`'s flags, because those are the first thing a reader types and the
install page shows six of them. They are read out of that script's `add_argument` calls by
PARSING the source, never by importing or running it -- running the installer to ask what flags
it has would risk installing something.

It still does not replace reading the page. A command can be spelled correctly, accepted by
the parser, and point at the wrong tree.

Placeholders are expected and skipped: `<config>`, `<name>`, `<N>`, `<u/m>` and friends.
"""
import ast
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

# Files a reader follows. notes/ is included: it is linked from the site and carries commands.
DOC_DIRS = ["docs", "notes"]
DOC_FILES = ["README.md", "INSTALL.md"]

PLACEHOLDER = re.compile(r"^<.*>$|^\$\{.*\}$|^N$|^X$")

# Commands whose --domain is the GENERATION domain and must be sim or real. The others
# (reconstruct, scene-up, new-variant) take a reconstruction config name there instead.
GENERATION_SIDE = {"generate", "bridge", "object-poses", "demos", "show"}

# The page that claims to list every command, and so has to.
INDEX_PAGE = "docs/pipeline.md"

# Where install.py's flags are declared. Read as text, never imported.
INSTALLER_SRC = os.path.join("tools", "_install_impl.py")

NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20,
}


def undocumented(commands):
    """Commands the parser offers that no page under ``docs/`` shows."""
    text = {}
    root = os.path.join(HERE, "docs")
    for dirpath, _dirs, names in os.walk(root):
        for n in names:
            if n.endswith(".md"):
                f = os.path.join(dirpath, n)
                text[f] = open(f, encoding="utf-8", errors="replace").read()
    missing = []
    for c in sorted(commands):
        pat = re.compile(r"momasplat\s+" + re.escape(c) + r"\b")
        if not any(pat.search(t) for t in text.values()):
            missing.append(c)
    return missing


def stated_count():
    """The command count ``INDEX_PAGE`` opens with, as ``(written, number)``.

    Returns ``(None, None)`` when the page states no count, which is also fine -- this only
    checks a claim that is actually made.
    """
    path = os.path.join(HERE, INDEX_PAGE)
    if not os.path.isfile(path):
        return None, None
    head = open(path, encoding="utf-8", errors="replace").read()[:400]
    m = re.search(r"\b([A-Za-z]+|\d+) commands\b", head)
    if not m:
        return None, None
    w = m.group(1)
    return w, (int(w) if w.isdigit() else NUMBER_WORDS.get(w.lower()))


def _ground_truth_counts():
    """Counts the docs make claims about, read from the repo rather than from prose."""
    import glob
    patches = len(glob.glob(os.path.join(HERE, "patches", "*.patch")))
    gm = os.path.join(HERE, ".gitmodules")
    subs = 0
    if os.path.isfile(gm):
        subs = len(re.findall(r"^\[submodule ",
                              open(gm, encoding="utf-8", errors="replace").read(),
                              re.M))
    return {"patch files": patches, "submodules": subs, "patched repos": patches}


# Prose claims about repo structure. Each is (regex, which ground-truth count it asserts).
# Kept deliberately narrow: an ambiguous phrasing is worse than no check, because a false
# positive trains you to ignore the checker.
COUNT_CLAIMS = [
    (r"\b([A-Za-z]+|\d+) patch files\b", "patch files"),
    # Only a claim about the TOTAL -- "Four submodules are pinned to ..." is a subset and
    # must not fire. Calibrated against notes/troubleshooting-full.md, which carries both
    # forms (it was docs/troubleshooting.md until that page was split, and AGENTS_REF.md
    # before that; neither is shipped now).
    (r"(?:all|holds|has|with|its)\s+\*{0,2}([A-Za-z]+|\d+)\*{0,2}\s+submodules\b", "submodules"),
    (r"patch check says OK for all ([A-Za-z]+|\d+)\s*\n?\s*repos", "patched repos"),
    (r"We modified \*\*([A-Za-z]+|\d+)\*\* of them", "patched repos"),
]


def count_claims():
    """Prose counts about the repo that disagree with the repo."""
    truth = _ground_truth_counts()
    out = []
    for rel in doc_paths():
        path = os.path.join(HERE, rel)
        try:
            text = open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for pat, key in COUNT_CLAIMS:
            for m in re.finditer(pat, text):
                w = m.group(1)
                n = int(w) if w.isdigit() else NUMBER_WORDS.get(w.lower())
                if n is None or truth.get(key) is None:
                    continue
                if n != truth[key]:
                    lineno = text.count("\n", 0, m.start()) + 1
                    out.append((rel, lineno,
                                f"says {w!r} {key}; the repo has {truth[key]}",
                                "a count written out in prose rots -- update it or drop it"))
    return out


def parser_map():
    """``{command: set of accepted option strings}`` from the CLI's own parser."""
    from momasplat.cli import build_parser

    p = build_parser()
    subs = [a for a in p._actions if getattr(a, "choices", None)]
    if not subs:
        raise SystemExit("check_docs_commands: no subparsers found on the CLI parser")
    out = {}
    for name, sp in subs[0].choices.items():
        flags = set()
        for act in sp._actions:
            flags.update(act.option_strings)
        out[name] = flags
    return out


def derived_flags():
    """``{command: {flag: help}}`` for flags the CLI works out for itself.

    A flag whose own ``--help`` says it is derived, or names a default, does not have to be
    typed -- so a page that shows it with a `<placeholder>` is asking the reader for a number
    the tool already has, and worse, for one they have no way to produce. That is exactly how
    `bridge --offset <N> --scale <u/m>` survived in five files after the tool stopped needing
    either: fixing one page does not grep the others, and a checker does.

    Read off the parser rather than a list here, so a flag that GAINS a derivation is covered
    without anyone remembering to add it.

    Returns:
        Mapping of command name to its derived flags and their help strings.
    """
    from momasplat.cli import build_parser

    p = build_parser()
    subs = [a for a in p._actions if getattr(a, "choices", None)]
    out = {}
    for name, sp in subs[0].choices.items():
        got = {}
        for act in sp._actions:
            h = (act.help or "").lower()
            if "derived from" in h or "default:" in h:
                for o in act.option_strings:
                    got[o] = act.help
        if got:
            out[name] = got
    return out


def installer_flags() -> set:
    """Every option string `install.py` accepts, parsed out of its `add_argument` calls.

    Deliberately static. Importing the installer runs its module body and asking its parser
    directly would mean calling `main()`, which installs things -- not something a check may do.
    """
    path = os.path.join(HERE, INSTALLER_SRC)
    tree = ast.parse(open(path, encoding="utf-8").read())
    flags = set()
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "add_argument"):
            for arg in node.args:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str) \
                        and arg.value.startswith("-"):
                    flags.add(arg.value)
    return flags


def installer_invocations(path):
    """``(line number, [flags])`` for each `install.py` invocation in a file."""
    out = []
    for i, line in enumerate(open(path, encoding="utf-8", errors="replace"), 1):
        s = line.strip().lstrip("$").strip()
        if not re.search(r"(?:^|\s)(?:python3?\s+)?(?:\S*/)?install\.py(?:\s|$)", s):
            continue
        s = re.split(r"\s+#", s)[0]
        # These lines are often prose with the command in inline code, so a token can arrive as
        # ``--rebuild`.`` -- strip markdown and sentence punctuation before judging the flag.
        flags = []
        for t in s.split():
            if not t.startswith("--"):
                continue
            t = t.split("=")[0].strip("`*_.,;:)\"'")
            if t.startswith("--") and len(t) > 2:
                flags.append(t)
        out.append((i, flags))
    return out


def doc_paths():
    paths = [os.path.join(HERE, f) for f in DOC_FILES]
    for d in DOC_DIRS:
        root = os.path.join(HERE, d)
        for dirpath, _dirs, names in os.walk(root):
            paths += [os.path.join(dirpath, n) for n in names if n.endswith(".md")]
    return [p for p in paths if os.path.isfile(p)]


def invocations(path):
    """``(line number, command, [flags])`` for each momasplat invocation in a file."""
    out = []
    for i, line in enumerate(open(path, encoding="utf-8", errors="replace"), 1):
        s = line.strip().lstrip("$").strip()
        # `momasplat x`, `bin/momasplat x`, `./bin/momasplat x`, `python -m momasplat x`
        m = re.match(r"^(?:\./)?(?:bin/)?momasplat\s+(.*)$", s) or \
            re.match(r"^python3?\s+-m\s+momasplat\s+(.*)$", s)
        if not m:
            continue
        rest = m.group(1)
        # Drop shell noise: comments, pipes, redirects, continuations.
        # ★ A REDIRECT'S `>` FOLLOWS WHITESPACE; A PLACEHOLDER'S DOES NOT. Splitting on a bare
        # `>` truncated every line at its first `<placeholder>`, which is most of them -- so
        # this tool's own flag check stopped before the rest of the line and reported a healthy
        # invocation count while seeing only part of each one. `--run <run_name> --bogus-flag`
        # passed. Require the `>` to be preceded by whitespace (optionally after an fd number).
        rest = re.split(r"\s+#|\||\s+\d?>>?|&&", rest)[0].replace("\\", " ").strip()
        toks = rest.split()
        if not toks:
            continue
        cmd, flags = toks[0], [t for t in toks[1:] if t.startswith("--")]
        if PLACEHOLDER.match(cmd) or cmd.startswith("-"):
            continue
        # Keep flag VALUES as well, so a real flag with an impossible value is catchable.
        vals = {}
        for j, t in enumerate(toks[1:], start=1):
            if t.startswith("--"):
                if "=" in t:
                    k, v = t.split("=", 1)
                    vals[k] = v
                elif j + 1 < len(toks) and not toks[j + 1].startswith("-"):
                    vals[t] = toks[j + 1]
        out.append((i, cmd, flags, vals))
    return out


# ── The documented environment-variable table ───────────────────────────────────────────────
# docs/pipeline.md lists 13 knobs with their defaults. That is 13 claims about code in six
# modules, and nothing tied them to it: a renamed knob would keep its row, and a retuned default
# would keep its number. Both are silent -- a reader exports a variable nothing reads and
# concludes the knob does not work.
_ENV_ROW = re.compile(r"^\|\s*`([A-Z][A-Z0-9_]+)`\s*\|\s*([^|]*?)\s*\|", re.M)
# Only compare DEFAULTS that are numeric. The prose ones ("searched for", "the config's `root:`",
# "unset") have no literal to compare against, so for those the check is only that the code
# reads the variable at all. Narrow on purpose: a false positive trains you to ignore this.
_NUMERIC = re.compile(r"^[-\u2212]?\d+(?:\.\d+)?$")


def _code_env_defaults():
    """Every environment variable the code reads, with its literal default where it has one."""
    found = {}
    roots = [os.path.join(HERE, d) for d in ("momasplat", "tools", "bin", "scripts")]
    files = []
    for r in roots:
        for dirpath, _, names in os.walk(r):
            files += [os.path.join(dirpath, n) for n in names
                      if n.endswith((".py", ".sh")) or n == "momasplat"]
    sh = os.path.join(HERE, "third_party", "epic-fields-code", "demo", "reconstruct_sparse.sh")
    if os.path.isfile(sh):
        files.append(sh)
    pats = [re.compile(r"""environ\.get\(\s*["']([A-Z][A-Z0-9_]+)["']\s*(?:,\s*["']?([^"'),]*)["']?)?"""),
            re.compile(r"""getenv\(\s*["']([A-Z][A-Z0-9_]+)["']\s*(?:,\s*["']?([^"'),]*)["']?)?"""),
            re.compile(r"""\$\{([A-Z][A-Z0-9_]+):-([^}]*)\}""")]
    for f in files:
        try:
            text = open(f, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for pat in pats:
            for m in pat.finditer(text):
                name, dflt = m.group(1), (m.group(2) or "").strip()
                # Keep the first literal default seen; a later bare read must not erase it.
                if name not in found or (not found[name] and dflt):
                    found[name] = dflt
    return found


def env_var_claims():
    """Rows of the documented env-var table that the code does not back up."""
    out = []
    code = _code_env_defaults()
    for rel in doc_paths():
        path = os.path.join(HERE, rel)
        try:
            text = open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for m in _ENV_ROW.finditer(text):
            name, doc_default = m.group(1), m.group(2)
            if not name.startswith(("MOMASPLAT_", "COLMAP_")):
                continue
            lineno = text[:m.start()].count("\n") + 1
            if name not in code:
                out.append((os.path.relpath(path, HERE), lineno,
                            f"{name} is documented but no code reads it",
                            "a knob nothing reads looks broken to whoever exports it"))
                continue
            doc_bare = doc_default.strip().strip("`").replace("\u2212", "-")
            code_bare = (code[name] or "").strip().replace("\u2212", "-")
            # Compare only when BOTH sides are clean literals. MOMASPLAT_NUM_THREADS reads
            # `str(cfg.get("num_threads", 8))`, i.e. its default comes from base.yaml, so there
            # is no literal here to compare and claiming a mismatch would be a false positive --
            # which this file already says is worse than no check. check_config_keys covers the
            # config side. Verified by hand: base.yaml carries num_threads: 8, matching the doc.
            if _NUMERIC.match(doc_bare) and _NUMERIC.match(code_bare):
                try:
                    same = abs(float(doc_bare) - float(code_bare)) < 1e-9
                except ValueError:
                    same = False
                if not same:
                    out.append((os.path.relpath(path, HERE), lineno,
                                f"{name} is documented as defaulting to {doc_bare}",
                                f"the code defaults it to {code_bare or '<no literal>'}"))
    return out


# ── Mixed placeholder and concrete IDENTITY flags in one invocation ─────────────────────────
# Hit twice on 2026-12-14: `--domain sim --variant <name>` (silently wrong for a real capture)
# and then `--domain <domain> --variant <name> --demo demo_8` in the SAME eleven lines. A reader
# substitutes the angle brackets and leaves the concrete value, so the command runs against
# somebody else's tree. Only these flags NAME WHAT THE READER OWNS; --samples 4 and --gpu 0 are
# legitimately concrete beside a placeholder and must not fire.
IDENTITY_FLAGS = ("--domain", "--variant", "--demo", "--run", "--recon")


def mixed_identity_flags():
    """Invocations where one identity flag is a placeholder and another is concrete."""
    out = []
    for path in doc_paths():
        rel = os.path.relpath(path, HERE)
        for lineno, cmd, flags, vals in invocations(path):
            present = {f: v for f, v in vals.items() if f in IDENTITY_FLAGS and v}
            if len(present) < 2:
                continue
            ph = {f for f, v in present.items() if PLACEHOLDER.match(v)}
            concrete = {f for f in present if f not in ph}
            if ph and concrete:
                out.append((
                    rel, lineno,
                    f"`momasplat {cmd}` mixes placeholder and concrete identity flags: "
                    + " ".join(f"{f} {present[f]}" for f in sorted(present)),
                    "a reader substitutes the <angle brackets> and leaves the rest, so the "
                    "command runs against someone else's tree -- make them all placeholders, "
                    "or all concrete"))
    return out


def main():
    pm = parser_map()
    problems = []
    seen = 0
    for path in doc_paths():
        rel = os.path.relpath(path, HERE)
        for lineno, cmd, flags, vals in invocations(path):
            seen += 1
            if cmd not in pm:
                problems.append((rel, lineno, f"no such command: {cmd!r}",
                                 "commands are: " + ", ".join(sorted(pm))))
                continue
            for f in flags:
                base = f.split("=")[0]
                if base not in pm[cmd]:
                    problems.append((rel, lineno,
                                     f"`momasplat {cmd}` has no flag {base}",
                                     "it accepts: " + " ".join(sorted(pm[cmd]))))
            # A real flag with an impossible value. This is the half the flag check misses:
            # notes/reproduce.md and the quickstart both told a reader to pass their own
            # reconstruction config as `--domain`, which these commands reject outright --
            # `--domain` is sim or real and the reader's own tree is the `--variant`.
            d = vals.get("--domain")
            if cmd in GENERATION_SIDE and d and not PLACEHOLDER.match(d) \
                    and d not in ("sim", "real"):
                problems.append((rel, lineno,
                                 f"`momasplat {cmd} --domain {d}` -- domain is 'sim' or 'real'",
                                 "a reconstruction config or your own tree goes in --variant"))
    problems += env_var_claims()
    problems += mixed_identity_flags()
    # A placeholder for a flag the tool derives. See derived_flags().
    df = derived_flags()
    for path in doc_paths():
        rel = os.path.relpath(path, HERE)
        for lineno, cmd, flags, vals in invocations(path):
            for f, v in vals.items():
                if f in df.get(cmd, {}) and PLACEHOLDER.match(v):
                    problems.append(
                        (rel, lineno,
                         f"`momasplat {cmd} {f} {v}` asks for a value the tool derives",
                         f"its help reads: {df[cmd][f]!r} -- drop the flag, or show a real "
                         "value if the page is about overriding it"))

    iflags = installer_flags()
    if not iflags:
        problems.append((INSTALLER_SRC, 0, "no install.py flags found to check against",
                         "the add_argument calls moved; update INSTALLER_SRC"))
    else:
        for path in doc_paths():
            rel = os.path.relpath(path, HERE)
            for lineno, flags in installer_invocations(path):
                for f in flags:
                    if f not in iflags:
                        problems.append((rel, lineno, f"`install.py` has no flag {f}",
                                         "it accepts: " + " ".join(sorted(iflags))))

    for c in undocumented(pm):
        problems.append((INDEX_PAGE, 0, f"`momasplat {c}` is in the CLI and in no page",
                         "every command the parser offers has to appear under docs/"))

    written, n = stated_count()
    if n is not None and n != len(pm):
        problems.append((INDEX_PAGE, 1,
                         f"the page opens with {written!r} commands; the CLI has {len(pm)}",
                         "a count written out in prose rots -- update it or drop it"))

    problems.extend(count_claims())

    if not problems:
        print(f"every documented momasplat command is real "
              f"({seen} invocations across {len(doc_paths())} files, "
              f"{len(pm)} commands)")
        return 0
    print(f"{len(problems)} problem(s) in the docs -- a command, flag or count that the repo "
          f"does not back up:\n")
    for rel, lineno, what, detail in problems:
        print(f"  {rel}:{lineno}  {what}")
        print(f"      {detail}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
