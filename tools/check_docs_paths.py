#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Repository paths the documentation names, checked against the files on disk.

A page that tells a reader to run a script which has since moved fails for them on their first
command and for nobody here, because the file is still on this machine under its old name in
some other checkout. This reads every markdown file the release ships and checks that each
repo-relative path it mentions exists.

It cannot tell a path you are recommending from one you are describing: a note explaining that
`docs/OLD_NAME.md` was renamed reads the same to a text scan as a page telling you to open it.
When you need to name a path that is gone, do not write it as a path.

Deliberately narrow, because a loose rule would drown in false positives: only paths beginning
with one of this repository's own top-level directories are checked. Output paths (`runs/...`),
anything holding a placeholder, and paths inside a capture are not this repository's to
guarantee.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Directories where a path can only mean a file of ours, so a miss is unambiguous.
#
# ★ bin/, scripts/ and third_party/ are DELIBERATELY NOT HERE, and the calibration is why.
#   Including them produced seven false positives against two real findings: `bin/nvcc` is
#   inside CUDA_HOME, `scripts/train.py` is the training repo's own file named in a table
#   about that repo, and `third_party/vggt-object-reconstruction` appears in a commented-out
#   line that says DROPPED. Each is a correct document. A checker that fires four times as
#   often on correct pages as on broken ones does not get run twice.
OWNED = ("momasplat/", "tools/", "configs/", "env/", "docs/", "notes/", "patches/")

# `foo/bar.py`, `foo/bar/`, with or without backticks or a markdown link around it.
PATH_RE = re.compile(r"[\w./-]+/[\w.-]+")

SKIP = re.compile(r"[<>${}*]|\.\.\.")


def candidates(text):
    stripped = text.lstrip()
    # A commented-out command is documentation of something NOT done; its paths need not exist.
    if stripped.startswith("#") and "/" in stripped:
        return
    for m in PATH_RE.finditer(text):
        p = m.group(0).rstrip(".,;:)")
        # A glob: `configs/recon_*.yaml` matches as `configs/recon_` because the regex stops at
        # the star, so look at what follows rather than at the match.
        nxt = text[m.end():m.end() + 1]
        if nxt in ("*", "?"):
            continue
        if SKIP.search(p):
            continue
        if p.startswith(OWNED):
            yield p


def md_files():
    out = [os.path.join(HERE, f) for f in ("README.md", "INSTALL.md", "AGENTS_REF.md")]
    for d in ("docs", "notes"):
        root = os.path.join(HERE, d)
        for dirpath, _dirs, names in os.walk(root):
            out += [os.path.join(dirpath, n) for n in names if n.endswith(".md")]
    return [p for p in out if os.path.isfile(p)]


LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def _slug(heading):
    """GitHub/mkdocs heading slug: lowercase, punctuation dropped, spaces to hyphens."""
    t = heading.strip().lower()
    t = re.sub(r"`|\*|_", "", t)
    t = re.sub(r"[^\w\s-]", "", t, flags=re.UNICODE)
    return re.sub(r"\s+", "-", t).strip("-")


def _anchors(path):
    out = set()
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return out
    for m in re.finditer(r"^#{1,6}\s+(.+?)\s*#*$", text, re.M):
        out.add(_slug(m.group(1)))
    # explicit html anchors, e.g. <a name="x"> or <a id="x">
    for m in re.finditer(r"<a\s+(?:name|id)=[\"\']([^\"\']+)", text):
        out.add(m.group(1).lower())
    return out


def bad_anchors():
    """Markdown links whose ``#fragment`` names no heading in the target page.

    mkdocs only validates these when the site is BUILT, and the docs env is a throwaway
    (env/requirements-docs.txt), so without this the check does not routinely run.
    """
    cache, out = {}, []
    for path in md_files():
        rel = os.path.relpath(path, HERE)
        try:
            text = open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for m in LINK_RE.finditer(text):
            href = m.group(1)
            if "#" not in href or href.startswith(("http://", "https://", "mailto:")):
                continue
            target, frag = href.split("#", 1)
            if not frag:
                continue
            tpath = path if not target else os.path.normpath(
                os.path.join(os.path.dirname(path), target))
            if not target and not os.path.isfile(tpath):
                continue
            if target and (not target.endswith(".md") or not os.path.isfile(tpath)):
                continue  # non-md or missing file: that is check_docs_paths' other job
            if tpath not in cache:
                cache[tpath] = _anchors(tpath)
            if frag.lower() not in cache[tpath]:
                lineno = text.count("\n", 0, m.start()) + 1
                out.append((rel, lineno, href))
    return out


def main():
    missing, checked = [], 0
    for path in md_files():
        rel = os.path.relpath(path, HERE)
        for i, line in enumerate(open(path, encoding="utf-8", errors="replace"), 1):
            for cand in candidates(line):
                checked += 1
                if not os.path.exists(os.path.join(HERE, cand)):
                    missing.append((rel, i, cand))
    # One path can be named on many lines; report each distinct path once, with a first sighting.
    seen, uniq = set(), []
    for rel, i, cand in missing:
        if cand not in seen:
            seen.add(cand)
            uniq.append((rel, i, cand))
    anch = bad_anchors()

    if not uniq and not anch:
        print(f"every repository path the docs name exists, and every #anchor resolves "
              f"({checked} references across {len(md_files())} files)")
        return 0
    if anch:
        print(f"{len(anch)} markdown link(s) whose #anchor names no heading:\n")
        for rel, i, href in anch:
            print(f"  {rel}:{i}  {href}")
        print()
        if not uniq:
            return 1
    print(f"{len(uniq)} path(s) the docs name and this checkout does not have:\n")
    for rel, i, cand in uniq:
        print(f"  {rel}:{i}  {cand}")
    print("\nEither the file moved and the page did not, or the page is describing something\n"
          "that was never committed. Both have shipped here before.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
