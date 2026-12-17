# Home

<p align="center">
  <img src="assets/images/generated_demos.jpg" alt="Twenty generated demonstrations from unseen base poses" width="900"/>
</p>

<p align="center"><i>Twenty pick-and-place demonstrations generated from base poses the robot never occupied.</i></p>

MoMaSplat generates new robot manipulation demonstrations from ones you already have, seen from
**camera viewpoints that were never recorded**. The scene and the manipulated object are
reconstructed as 3D Gaussian splats, the robot is re-rendered in simulation from a new base pose,
and the three layers are composited into a new demonstration.

Visuomotor policies trained by imitation are highly sensitive to camera viewpoint, and a mobile
manipulator's camera moves with its base. MoMaSplat turns one recorded demonstration into many,
each from a base pose the robot never actually occupied — including the dynamic object
interaction, not just a static background.

## Documentation

- [Install](install.md) — the two conda environments, step by step
- [Quickstart](quickstart.md) — reconstruct a capture and generate your first demonstration
- [Pipeline](pipeline.md) — every command, and what each stage writes
- [Policy learning](policy-learning.md) — training on the generated demonstrations
- [Troubleshooting](troubleshooting.md) — the failures that actually happen, and what to do about
  them

!!! tip "Using an AI agent to help you set this up?"
    Hand it [`AGENTS_REF.md`](https://github.com/arnavbalaji/momasplat/blob/main/AGENTS_REF.md)
    from the repository — the long-form record of what goes wrong and why.
