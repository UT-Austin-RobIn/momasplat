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
  📚 <a href="https://robin-lab.cs.utexas.edu/momasplat/documentation/"><b>Documentation</b></a>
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
git clone --recurse-submodules https://github.com/UT-Austin-RobIn/momasplat.git
cd momasplat
export PATH="$PWD/bin:$PATH"
```

`--recurse-submodules` is not optional — the pipeline code is twelve submodules under
`third_party/`, and a plain clone leaves them empty. Then install Isaac Sim through
BEHAVIOR-1K's own script and the rest with `install.py`:

```bash
conda create -n momasplat_gen python=3.10 pip setuptools -c conda-forge -y && conda activate momasplat_gen

python -m pip install torch==2.6.0+cu124 torchvision==0.21.0+cu124 \
    --index-url https://download.pytorch.org/whl/cu124

(cd third_party/BEHAVIOR-1K && ./setup.sh --omnigibson --bddl --dataset --cuda-version 12.4)

python -c "import omnigibson, torch; print(torch.__version__, torch.cuda.is_available())"
python install.py
momasplat check
```

That `print` should say **`2.6.0+cu124 True`** — the pin held. If it does not, `setup.sh` took
torch with it; `python install.py --fix-torch` repairs that and carries on.

Pin torch before the simulator installs. Skip it and `setup.sh` leaves you on 2.14.1+cu130 with
CUDA unavailable, measured on four clean runs — its own pin only applies under `--new-env`. Pin
first and it leaves yours alone.

`check` says what is missing and what it is for. `install.py --dry-run` previews without
installing, but on a fresh clone it reports every component missing and exits non-zero, which is
the correct answer rather than a failure — so it is not part of the sequence above.

**[Full instructions →](https://robin-lab.cs.utexas.edu/momasplat/documentation/install/)** ·
[Quickstart](https://robin-lab.cs.utexas.edu/momasplat/documentation/quickstart/) ·
[Troubleshooting](https://robin-lab.cs.utexas.edu/momasplat/documentation/troubleshooting/)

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
