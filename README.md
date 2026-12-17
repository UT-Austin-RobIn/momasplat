# MoMaSplat

### Dynamic Novel-View Demonstration Augmentation for Mobile Manipulation

<p align="center">
  <img src="docs/assets/images/generated_demos.jpg" alt="Twenty generated demonstrations from unseen base poses" width="900"/>
</p>

<p align="center"><i>Twenty pick-and-place demonstrations generated from base poses the robot never occupied.</i></p>

<p align="center">
  🌐 <a href="https://robin-lab.cs.utexas.edu/momasplat"><b>Website</b></a>
  &nbsp;·&nbsp;
  📄 <a href="https://arxiv.org/abs/2611.08372"><b>Paper</b></a>
  &nbsp;·&nbsp;
  📚 <a href="https://arnavbalaji.github.io/momasplat/"><b>Documentation</b></a>
</p>

Visuomotor policies are highly sensitive to camera viewpoint, and on a mobile manipulator the
camera moves with the base. MoMaSplat turns one recorded demonstration into many, each seen from
a base pose the robot never occupied — carrying the object interaction across, not just the
static background.

The scene and the manipulated object are reconstructed as 3D Gaussian splats, the robot is
re-rendered by inverse kinematics from the new base pose, and the three layers are composited
into a new demonstration. Simulated and real captures run the same stages with the same commands.

## Install

```bash
git clone --recurse-submodules https://github.com/arnavbalaji/momasplat.git
cd momasplat
export PATH="$PWD/bin:$PATH"
```

`--recurse-submodules` is not optional — the pipeline code is twelve submodules under
`third_party/`, and a plain clone leaves them empty. Then install Isaac Sim through
BEHAVIOR-1K's own script and the rest with `install.py`:

```bash
conda create -n momasplat_gen python=3.10 pip setuptools -c conda-forge -y && conda activate momasplat_gen

# Pin torch BEFORE the simulator installs -- setup.sh leaves it alone, and skipping this is
# what leaves you on a torch that cannot see the GPU.
python -m pip install torch==2.6.0+cu124 torchvision==0.21.0+cu124 \
    --index-url https://download.pytorch.org/whl/cu124

(cd third_party/BEHAVIOR-1K && ./setup.sh --omnigibson --bddl --dataset --cuda-version 12.4)

python install.py --dry-run      # what it would install, and what is missing. Run before
                                 # installing, this lists everything and exits non-zero --
                                 # that is the honest answer, not a failure.
python install.py
momasplat check                  # what is missing, and what for
```

Pinning torch first is what makes `--fix-torch` unnecessary. Measured on four clean
runs: skip it and `setup.sh` leaves torch at 2.14.1+cu130 with CUDA unavailable, because its
own pin only applies under `--new-env`. Install the pin first and that script leaves it
untouched; `install.py --fix-torch` is the repair if you skipped it.

**[Full instructions →](https://arnavbalaji.github.io/momasplat/install/)** ·
[Quickstart](https://arnavbalaji.github.io/momasplat/quickstart/) ·
[Troubleshooting](https://arnavbalaji.github.io/momasplat/troubleshooting/)

## Citation

```bibtex
@article{kumar2026momasplat,
  title   = {MoMaSplat: Dynamic Novel-View Demonstration Augmentation for Mobile Manipulation},
  author  = {Kumar, Sateesh and Balaji, Arnav and Bahety, Arpit and Peri, Skand and
             Pavlakos, Georgios and Mart{\'i}n-Mart{\'i}n, Roberto},
  journal = {arXiv preprint arXiv:2611.08372},
  year    = {2026}
}
```

## Acknowledgements

MoMaSplat builds on [BEHAVIOR-1K / OmniGibson](https://behavior.stanford.edu/),
[gsplat](https://github.com/nerfstudio-project/gsplat),
[WildGaussians](https://github.com/jkulhanek/wild-gaussians),
[VGGT](https://github.com/facebookresearch/vggt),
[COLMAP](https://colmap.github.io/) and
[Grounded SAM 2](https://github.com/IDEA-Research/Grounded-SAM-2).
