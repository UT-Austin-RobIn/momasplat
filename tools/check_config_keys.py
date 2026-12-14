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


# ---------------------------------------------------------------------------------------------
# Gauge consistency.
#
# A variant that points at a DIFFERENT scene reconstruction is pointing at a different COLMAP
# GAUGE, and `scene_up` / `scene_units_per_metre` are expressed in that gauge. Nothing derived
# from the old one transfers. How badly they differ is not subtle: the three sim variants carry
# [0.202,-0.467,0.861], [0.227,0.927,-0.299] and [-0.000,0.678,0.735] -- three reconstructions of
# one room, three verticals tens of degrees apart.
#
# A variant that overrides `scene_checkpoint` and inherits either gauge value is therefore making
# a claim it has not shown. The claim can be TRUE -- the four real variants inherit real.yaml's
# vector and the image check in `object-poses` reads 3.6 deg there -- but it has to be recorded,
# because the alternative is the defect that cost this project a 0.392 placement IoU: a scene_up
# silently tens of degrees wrong, with nothing downstream able to tell.
#
# So: inheriting is allowed, stating nothing is not. Acknowledge it with a comment line
#     # gauge-inherited-ok: scene_up -- <how it was validated>
GAUGE_KEYS = ("scene_up", "scene_units_per_metre")
ACK_RE = re.compile(r"^\s*#\s*gauge-inherited-ok:\s*([a-z_]+)\s*--\s*\S", re.M)


def _sets_key(text, key):
    return re.search(r"^\s*" + re.escape(key) + r"\s*:", text, re.M) is not None


def gauge_problems():
    """Variants that re-point `scene_checkpoint` without re-deriving or acknowledging the gauge."""
    out = []
    for path in sorted(glob.glob(os.path.join(HERE, "configs", "*.yaml"))):
        name = os.path.basename(path)
        if name in ("base.yaml", "sim.yaml", "real.yaml") or name.startswith("recon_"):
            continue  # base and the two domain configs are the gauge's origin, not inheritors
        try:
            text = open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        if not _sets_key(text, "scene_checkpoint"):
            continue  # same reconstruction as its domain -> same gauge, nothing to re-derive
        acked = {m.group(1) for m in ACK_RE.finditer(text)}
        for k in GAUGE_KEYS:
            if not _sets_key(text, k) and k not in acked:
                out.append((name, k))
    return out


# ---------------------------------------------------------------------------------------------
# The robot layer's camera must be the capture's own camera.
#
# `K_ros` sets the intrinsics Isaac renders the robot with. When no config supplied it, the code
# fell back to DEFAULT_K_ROS[1080] -- fx 1507.21, the REAL robot's camera -- and silently rendered
# every SIM robot layer 3.05% small, 26 px at 850 px from centre. Its own comment records that.
# Both domain configs now set it, so the fallback is unreachable, but the configs ask a human to
# "keep the two in step" with intrinsics.json. This checks it instead.
def kros_mismatches():
    """Domain configs whose `K_ros` disagrees with their own `intrinsics.json`."""
    import json
    out = []
    for dom in ("real", "sim"):
        path = os.path.join(HERE, "configs", f"{dom}.yaml")
        if not os.path.isfile(path):
            continue
        text = open(path, encoding="utf-8", errors="replace").read()
        m = re.search(r"^K_ros:\n((?:\s*-\s*\[[^\]]*\]\s*\n){3})", text, re.M)
        ij = re.search(r"^intrinsics_json:\s*(\S+)", text, re.M)
        if not m or not ij:
            continue
        nums = [[float(x) for x in re.findall(r"-?\d+\.?\d*", row)]
                for row in m.group(1).strip().split("\n")]
        jf = ij.group(1).replace("${root}", os.path.dirname(HERE))
        if not os.path.isfile(jf):
            continue
        k = json.load(open(jf))
        for got, want, name in ((nums[0][0], k["fx"], "fx"), (nums[1][1], k["fy"], "fy")):
            if abs(got - want) > 1e-3:
                out.append((dom, name, got, want))
    return out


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

    kros = kros_mismatches()
    if kros:
        print(f"[ERROR] {len(kros)} robot-camera value(s) that disagree with the capture's own "
              f"intrinsics.json:\n")
        for dom, name, got, want in kros:
            print(f"  configs/{dom}.yaml  K_ros {name} = {got} but intrinsics.json says {want}")
        print("\nThe robot layer would render at a different focal length from the one the demo")
        print("was recorded at. A 3.05% error here is 26 px at 850 px from the principal point.")
        return 1

    gauge = gauge_problems()
    if gauge:
        print(f"[ERROR] {len(gauge)} variant/gauge value(s) inherited across a different scene "
              f"reconstruction without being re-derived or acknowledged:\n")
        for name, k in gauge:
            print(f"  configs/{name}  overrides scene_checkpoint but neither sets nor "
                  f"acknowledges {k}")
        print("\nA different scene_checkpoint is a different COLMAP gauge, and both gauge values")
        print("are expressed in it -- the three sim variants' verticals are tens of degrees apart.")
        print("Either set the key for this reconstruction, or record that the inherited value was")
        print("checked, with the evidence:")
        print("    # gauge-inherited-ok: scene_up -- object-poses' image check reads 3.6 deg here")
        if not dead:
            return 1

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
