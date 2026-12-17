# -*- coding: utf-8 -*-
"""Find every module a TRACKED file imports that exists only as an UNTRACKED file beside it.

Run from the repository root:   python tools/check_untracked_imports.py

A release can only ship what git tracks, so a bare `from X import ...` that resolves to an
untracked file beside the importer works for whoever wrote it and has never worked in a clone.
That is not hypothetical: `object-gsplat/detect_outliers.py` was exactly this, and it broke the
scene stage's last sub-step -- after the splat had finished training -- for every reader.

Calibrate it before trusting a clean result: "0 hits" is also what a broken detector prints.
  The known positive is reproducible in two commands:
      git -C third_party/object-gsplat rm --cached -q detect_outliers.py
      python tools/check_untracked_imports.py      # must flag it
      git -C third_party/object-gsplat add detect_outliers.py

It checks ABSOLUTE imports only (`n.level == 0`), so a package-relative
`from . import sibling` of an untracked file is NOT covered. Widening it could surface
new hits, so that is left as a known limit rather than a same-day change.

That is the exact shape of the detect_outliers.py defect: the import resolves on the author's
machine because the file is sitting there, and a clone has never contained it.
"""
import ast, os, subprocess, sys

def tracked(repo):
    out = subprocess.run(["git", "ls-files"], cwd=repo, capture_output=True, text=True)
    return set(out.stdout.split())

def local_imports(path):
    try:
        tree = ast.parse(open(path, encoding="utf-8", errors="replace").read())
    except Exception:
        return set()
    names = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                names.add(a.name.split(".")[0])
        elif isinstance(n, ast.ImportFrom):
            if n.level == 0 and n.module:
                names.add(n.module.split(".")[0])
    return names

repos = [os.path.join("third_party", d) for d in sorted(os.listdir("third_party"))
         if os.path.isdir(os.path.join("third_party", d, ".git")) or
            os.path.isfile(os.path.join("third_party", d, ".git"))]
repos.append(".")
hits = 0
for repo in repos:
    tr = tracked(repo)
    for rel in sorted(tr):
        if not rel.endswith(".py"):
            continue
        full = os.path.join(repo, rel)
        if not os.path.isfile(full):
            continue
        here = os.path.dirname(rel)
        for mod in local_imports(full):
            cand_f = os.path.join(here, mod + ".py") if here else mod + ".py"
            cand_p = os.path.join(here, mod, "__init__.py") if here else os.path.join(mod, "__init__.py")
            for cand in (cand_f, cand_p):
                on_disk = os.path.isfile(os.path.join(repo, cand))
                if on_disk and cand not in tr:
                    print(f"  {repo}/{rel}\n    imports '{mod}' -> {cand} exists but is UNTRACKED")
                    hits += 1
print(f"\n{hits} untracked-but-imported module(s)")
# REFUSE on a hit. This printed its findings and exited 0 regardless, so it sat in the
# release suite as a gate that could not fail -- the shape this repo keeps paying for.
# `sys` was already imported and never used, which is the tell that the exit was meant
# and dropped.
if hits:
    print("A clone would not contain these files, so the import that resolves here "
          "fails there.\nEither `git add` them or stop importing them.")
sys.exit(1 if hits else 0)
