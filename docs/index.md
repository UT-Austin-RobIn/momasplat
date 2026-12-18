# Home

<p align="center">
  <img src="assets/images/generated_demos.jpg" alt="Twenty generated demonstrations from unseen base poses" width="900"/>
</p>

<p align="center"><i>Twenty pick-and-place demonstrations generated from base poses the robot never occupied.</i></p>

MoMaSplat generates new robot manipulation demonstrations from ones you already have, seen from
**camera viewpoints that were never recorded**.

Visuomotor policies are sensitive to camera viewpoint, and a mobile manipulator's camera moves
with its base, so a policy trained from one parking spot tends not to transfer to another.
MoMaSplat reconstructs the scene and the manipulated object as separate 3D Gaussian splats,
re-renders the robot in simulation from a new base pose, and composites the three layers into a
new demonstration. The moving object is re-rendered too, not only the static background.

## Documentation

- [Install](install.md) — the two conda environments, step by step
- [Quickstart](quickstart.md) — reconstruct a capture and generate your first demonstration
- [Pipeline](pipeline.md) — every command, and what each stage writes
- [Policy learning](policy-learning.md) — training on the generated demonstrations
- [Troubleshooting](troubleshooting.md) — the failures that actually happen, and what to do about
  them
