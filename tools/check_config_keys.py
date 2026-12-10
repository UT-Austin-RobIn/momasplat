#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Every key in `configs/`, checked against whether any code on the pipeline path names it.

A config key that nothing reads is worse than clutter, because `reconstruct.py` forwards
whatever it finds under a stage heading into that stage's own config: the key reaches the
script, the script ignores it, and nothing anywhere says so. The defect that prompted this was
`expect_ckpt`, which sat under `object:` in `recon_real.yaml` and `recon_sim.yaml` pointing at
`scratchpad/realobj/sat_vp2_scaled.pt` -- a file only the development machine has. The
quickstart tells a reader to COPY one of those files for their own capture, so they inherited
that path with no way to discover it did nothing.

The test is deliberately crude: a key passes if its name appears as a whole word anywhere in
`momasplat/`, `scripts/` or `third_party/`. That is loose on purpose -- several stage scripts
read their config by name-in-a-dict rather than through a schema, so anything stricter would
fire on keys that are genuinely consumed. It therefore CANNOT catch a dead key whose name
collides with an ordinary identifier; it catches the distinctive ones, which is where this class
of defect actually lives.
"""
from __future__ import annotations

import glob
import os
import re
import sys

import yaml

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE_DIRS = ("momasplat", "scripts", "third_party")
CODE_SUFFIXES = (".py", ".sh", ".yaml", ".yml")
SKIP_PARTS = (".git", "__pycache__", "/docs", "/test")

# Short names collide with ordinary identifiers too easily to say anything about.
MIN_KEY_LEN = 4


def code_text() -> str:
    """Every line of code on the pipeline path, concatenated."""
    out = []
    for d in CODE_DIRS:
        for dirpath, _dirs, names in os.walk(os.path.join(HERE, d)):
            if any(p in dirpath for p in SKIP_PARTS):
                continue
            for n in names:
                if n.endswith(CODE_SUFFIXES):
                    try:
                        out.append(open(os.path.join(dirpath, n), encoding="utf-8",
                                        errors="replace").read())
                    except OSError:
                        pass
    return "\n".join(out)


def config_keys() -> dict:
    """``{key: {config files it appears in}}`` over every mapping in every config."""
    found: dict = {}

    def walk(obj, where: str) -> None:
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(k, str):
                    found.setdefault(k, set()).add(where)
                walk(v, where)
        elif isinstance(obj, list):
            for v in obj:
                walk(v, where)

    for f in sorted(glob.glob(os.path.join(HERE, "configs", "*.yaml"))):
        walk(yaml.safe_load(open(f, encoding="utf-8")) or {}, os.path.basename(f))
    return found


def main() -> int:
    text = code_text()
    keys = config_keys()
    dead = []
    for k, files in sorted(keys.items()):
        if len(k) < MIN_KEY_LEN:
            continue
        if re.search(r"(?<![A-Za-z0-9_])" + re.escape(k) + r"(?![A-Za-z0-9_])", text):
            continue
        dead.append((k, sorted(files)))

    if not dead:
        print(f"[INFO] every config key is named by some code "
              f"({len(keys)} distinct keys across {len(glob.glob(os.path.join(HERE, 'configs', '*.yaml')))} configs)")
        return 0

    print(f"[ERROR] {len(dead)} config key(s) that no code reads:\n")
    for k, files in dead:
        print(f"  {k}")
        print(f"      in {', '.join(files)}")
    print("\nA stage forwards unknown keys into its own config and ignores them, so these are")
    print("silent. Remove them, or point them at something that is read.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
