# Installation

## Prerequisites

- **Conda / Miniconda**
- **One CUDA GPU.** An IK lane holds about 19 GB, so a 48 GB card fits two.
- **Disk**, measured on a clean run: **21 GB** for the environment with Isaac (7.6 GB without
  it, if you are only reconstructing), plus **7.5 GB** of model weights, plus BEHAVIOR-1K's own
  `--dataset`. Captures and run outputs are far larger than any of it.
- Isaac Sim's own prerequisites, which are in the
  [BEHAVIOR-1K](https://github.com/StanfordVL/BEHAVIOR-1K) documentation.

!!! warning "Settle Isaac Sim first"
    Isaac will not install on every machine, and it is the only hard part here. If you are
    choosing hardware, resolve it before anything else.

    **You do not have to stop if it will not install.** Isaac is needed by exactly one step — the
    inverse kinematics inside generation. Every reconstruction stage runs without it, which is
    the slow, GPU-hungry half. [`notes/second-machine.md`](https://github.com/arnavbalaji/momasplat/blob/main/notes/second-machine.md) has that
    environment recipe and a table of what runs where.

## 1. Clone the repository

```bash
git clone --recurse-submodules https://github.com/arnavbalaji/momasplat.git
cd momasplat
export PATH="$PWD/bin:$PATH"        # so `momasplat ...` works from anywhere
```

`--recurse-submodules` matters: the pipeline code lives in `third_party/` as twelve submodules,
pinned at the commits this was run with. A plain clone leaves them empty and nothing works. If
you already cloned without it:

```bash
git submodule update --init --recursive
```

`install.py` checks this before doing anything, because the first symptom of an empty submodule
is a pip failure on a path that exists but holds nothing.

## 2. Install the simulator

Isaac Sim and OmniGibson own their own install, and BEHAVIOR-1K's own script does it. Make the
environment yourself so it has the name the rest of this uses, then let that script fill it:

```bash
conda create -n momasplat_gen python=3.10 pip setuptools -c conda-forge -y
conda activate momasplat_gen

cd third_party/BEHAVIOR-1K
./setup.sh --omnigibson --bddl --dataset --cuda-version 12.4
cd ../..
```

!!! warning "`pip` is not optional on that line"
    `conda create ... python=3.10 -c conda-forge` installs **python and nothing else**. The
    setup script below calls a bare `pip`, which then resolves to another environment's and
    installs there — silently, with no error. `install.py` refuses an interpreter without pip,
    but by then the damage is done, so put it on the create line.

`--bddl` is not optional — `--omnigibson` refuses without it. `--dataset` is what downloads the
Tiago robot assets, which generation renders. Add `--accept-conda-tos --accept-nvidia-eula
--accept-dataset-tos` to run it unattended; see `./setup.sh --help` for the rest.

### Expect the wrong torch, and fix it

`setup.sh` exits 0 and leaves **the wrong torch behind** — not sometimes, every time you follow
the order above. The pinned `torch==2.6.0+cu124` lives inside `if [ "$NEW_ENV" = true ]` in
`setup.sh`, so it is installed **only** when you let that script create its own `behavior`
environment. You created the environment yourself, so that step is skipped, and `isaacsim` —
which asks for nothing more specific than `torch>=2.5.1` — pulls the newest torch there is.

Measured on a clean run of exactly these commands: **torch 2.14.1+cu130, with
`torch.cuda.is_available()` False**, because cu130 wheels cannot drive a CUDA 12.x installation.

```bash
python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
# if this is not 2.6.0+cu124 True:
python install.py --fix-torch        # installs the pin, then carries on with the install
```

`install.py` refuses to build anything on a torch it was not pinned against, and names that
flag when it does. Correcting torch *after* Isaac is installed is safe — verified: `omnigibson`
still imports and `torch.cuda.is_available()` comes back True.

Doing it by hand works just as well, and either order is fine — `isaacsim` is satisfied by
2.6.0, so installing the pin *before* `setup.sh` means pip leaves it alone:

```bash
python -m pip install torch==2.6.0+cu124 torchvision==0.21.0+cu124 \
    --index-url https://download.pytorch.org/whl/cu124
```

!!! note "Using BEHAVIOR-1K's own environment instead"
    `./setup.sh --new-env ...` creates one called `behavior`. That works too — set
    `MOMASPLAT_ENV=behavior` and everything here uses it.

Check it before going on:

```bash
python -c "import omnigibson, torch; print(torch.__version__, torch.cuda.is_available())"
# expect: 2.6.0+cu124 True
```

## 3. Install MoMaSplat

```bash
python install.py --dry-run    # see every command first, run nothing
python install.py
```

It installs splatting, COLMAP, segmentation and object reconstruction into whichever
environment owns the interpreter you ran it with, applies our patches to the upstream
repositories we cannot fork, fetches the SAM-2 and GroundingDINO weights (~2.5 GB), and verifies
each step. It stops at the first failure, because that step's own error is the one worth
reading; run it again afterwards and what already succeeded is skipped.

A few things worth knowing:

- Every `pip install` is constrained to `torch==2.6.0+cu124`. `transformers`, `timm` and
  `kornia` will each happily pull a newer torch, which silently breaks Isaac and gsplat.
- **Four steps compile CUDA extensions** — `fused-ssim`, the WildGaussians rasteriser,
  `simple_knn`, curobo — a few minutes each with no output. They are skipped once they import;
  `--rebuild` forces them, which you need after any torch change.
- Those builds need a CUDA **toolkit**, not just a driver. If there is no system `nvcc`,
  `install.py` installs `cuda-nvcc`, `cuda-cudart-dev`, `cuda-cudart` and `cuda-cccl` at 12.4
  and exports `CUDA_HOME`. Set `CUDA_HOME` yourself to use one you already have.
- `--no-checkpoints` skips the weights and lists them as deferred rather than failing.

!!! warning "Installing the toolkit by hand? Pin all four to the same minor"
    `cuda-cudart` is the one that is easy to leave off, and leaving it off makes every CUDA
    extension fail at the link step with `ld: cannot find -lcudart` —
    [why](troubleshooting.md#cuda-extension-builds).

!!! note "Installing where there is no GPU"
    It works. `install.py` sets `TORCH_CUDA_ARCH_LIST="7.5;8.0;8.6;8.9+PTX"` when it finds no
    device, because torch otherwise cannot tell what to compile for; set it yourself for a card
    outside that range.

## 4. Check the install

```bash
momasplat check                # or: python install.py --check
```

It reports every component the pipeline imports and, for anything missing, what it is needed
for. A clean run prints *"Everything the pipeline imports is present."*

The last two checks matter most, because a missing package is not the only way this goes wrong:
`pipeline imports` catches a repository that is present but not where a stage looks for it, and
`object splat loader` imports the file generation loads at runtime to rebuild the splat — a gap
there surfaces minutes into a run rather than now.

!!! note "`check` and `install.py` count different things"
    `check` answers "can I run the pipeline", so it counts a missing GPU and a missing Isaac.
    The install's own exit code counts **only what `install.py` installs**, so a complete
    install still exits 0 on a machine with no GPU, or where you installed Isaac separately.

Then run one small thing end to end before trusting a batch — a few demos through `prep` and
`segment`, and **look at the masks**.

## Where your data lives

Every config inherits one `root:` — the directory holding captures and run outputs. It is the
only value that cannot be right on two different machines, so set it once rather than editing
eleven YAML files:

```bash
export MOMASPLAT_ROOT=/path/to/your/data
```

`bin/momasplat` runs every command inside the environment for you. It finds conda in the usual
places; if yours is somewhere else, either `conda activate momasplat_gen` first or set
`MOMASPLAT_CONDA=/path/to/bin/conda`.

Leave it unset and the config's own `root:` is used. Point it at a directory that does not exist
and every command stops immediately and says so.

## The second environment: policy learning

Training a policy on the generated demonstrations is a separate environment, and that is
deliberate: the training repository pins `torch==2.7.0` while generation is held at
`2.6.0+cu124` by Isaac Sim.

```bash
conda env create -f env/environment-il.yml      # creates momasplat_il
conda activate momasplat_il
python install.py --il
```

!!! note "Why two environments"
    The training repository pins `torch==2.7.0`; generation is held at `2.6.0+cu124` by Isaac
    Sim. `--il` therefore installs without the generation constraint file.

See [Policy learning](policy-learning.md).

---

When something here goes wrong, [Troubleshooting](troubleshooting.md) has the specific causes —
most of this stack fails quietly and surfaces hours later somewhere unrelated.
