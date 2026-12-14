#!/usr/bin/env python
"""Fit the odometry->scene Sim(3) for one demo: the transform that puts the object where the robot can reach it.

    conda activate momasplat_gen
    python scripts/fit_bridge.py --domain real --variant real_scratch --demo demo_59

This is the SECOND of the pipeline's two Sim(3)s and the one no reconstruction stage
produces. (The first, object->scene, is paper 6.3 and comes out of scripts/object_splat.py.)
Without this file generation places the object in the wrong world position -- it was 5.19 m
out before this command existed -- and every sampled base pose then faces the wrong way.

INPUTS   the scene COLMAP model, scene_poses_full_<demo>.npz, and the robot's own
         proprioception (obs/base + head FK). No ground truth, nothing hand-tuned.

         --offset  LOCAL = GLOBAL - offset for this demo. Derived from
                   global_start_end_frames.json, printed with the arithmetic it used, and
                   measured correct on both captures (624 on the sim demo, 664 on the real
                   one). ** A WRONG VALUE IS SILENT, ** so read the line it prints; three
                   OTHER ways of deriving it were tried and measured wrong, which is why it
                   refuses rather than guessing when it cannot derive one.
         --scale   scene COLMAP units per metre. Taken from the config's own
                   scene_units_per_metre, which `new-variant` wrote from this tree's gauge.
                   It is NOT one number for a whole capture -- two navigation demos of the
                   same real capture disagree by 30% -- so pass --scale to use a value
                   measured at the demo you are generating if you have one.

OUTPUTS  runs/sim3_<domain>_<variant>_<demo>.json. Point the config's `sim3_json` at it.

LOOK AT  the CHECK line it prints: the back-projected object centroid's distance from the
         arm's end effector at the grasp frame. ~0.05-0.2 m is plausible; metres means the
         bridge is wrong. The command says which source it used for that check and says so
         plainly when it cannot check at all.
         ** Judge a bridge by OBJECT PLACEMENT, never by camera residual. ** A fit with 118
         cameras and a 7 cm residual was still wrong by 155 degrees of rotation.

This is a thin entry point: it runs the same code as `bin/momasplat bridge`, so there is ONE
implementation and the spellings cannot drift apart. `--help` lists every flag.

* Activate the environment first. A bare `python` on this box is the SYSTEM python 2.7,
  which cannot even parse this package. `bin/momasplat` resolves the interpreter itself if
  you would rather not activate anything.
"""
import sys

# Fail with a SENTENCE, not a traceback, when run by the wrong interpreter. Keep EVERYTHING
# above this guard plain ASCII and py2-parseable, or the file dies at PARSE time and the
# guard never runs -- which is what happened the first time these scripts were written.
if sys.version_info < (3, 8):
    sys.stderr.write(
        "\n  This needs the pipeline's python, not the system one.\n"
        "  You are running python %d.%d from %s\n\n"
        "      conda activate momasplat_gen\n"
        "      python %s --help\n\n"
        "  Or use the wrapper, which finds the environment itself:\n"
        "      bin/momasplat bridge --help\n\n"
        % (sys.version_info[0], sys.version_info[1], sys.executable, sys.argv[0]))
    raise SystemExit(2)

import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from momasplat.cli import main

if __name__ == "__main__":
    # argparse below prints only the flags. Lead with this file's own docstring, which is
    # where the inputs, the outputs and the thing to look at are written down.
    if "-h" in sys.argv[1:] or "--help" in sys.argv[1:]:
        sys.stdout.write((__doc__ or "").rstrip() + "\n\n" + "-" * 70 + "\n\n")
    sys.argv = [sys.argv[0], "bridge"] + sys.argv[1:]
    sys.exit(main())
