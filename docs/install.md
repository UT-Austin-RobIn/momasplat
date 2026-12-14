# Installation

## Prerequisites

- **Conda / Miniconda**, with `conda activate` working in your shell. If it answers
  *"Run 'conda init' before 'conda activate'"*, either run `conda init bash` and open a new
  shell, or `source <your-conda>/etc/profile.d/conda.sh` first. Shared machines often ship conda
  without that step, and it stops the very first command below.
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

# Pin torch BEFORE the simulator installs. isaacsim asks only for torch>=2.5.1 and accepts
# 2.6.0, so setup.sh leaves this alone -- measured, and it saves you the repair below.
python -m pip install torch==2.6.0+cu124 torchvision==0.21.0+cu124 \
    --index-url https://download.pytorch.org/whl/cu124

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

### Check torch survived, and repair it if you skipped the pin

```bash
python -c "import omnigibson, torch; print(torch.__version__, torch.cuda.is_available())"
# expect 2.6.0+cu124 True
```

With the pin above in place this passes and there is nothing to do. **Without it, `setup.sh`
exits 0 and leaves the wrong torch behind — not sometimes, every time.** Its own
`torch==2.6.0+cu124` sits inside `if [ "$NEW_ENV" = true ]`, so you get it only by letting that
script create its own environment; in one you made yourself that step is skipped and `isaacsim`
pulls the newest torch there is. Measured on four separate clean runs: **2.14.1+cu130, with
`torch.cuda.is_available()` False**, because cu130 wheels cannot drive a CUDA 12.x installation.

```bash
python install.py --fix-torch        # installs the pin, then carries on
```

Repairing it *after* Isaac is installed is safe — verified: `omnigibson` still imports and CUDA
comes back True. `install.py` refuses to build anything on a torch it was not pinned against, and
names that flag when it does, so a skipped pin costs you a message and one command, not a
reinstall.

!!! warning "Do not use `setup.sh --new-env`"
    BEHAVIOR-1K's own README offers `./setup.sh --new-env`, which creates an environment called
    `behavior`. **It does not work** — measured 2026-12-14, and it fails in a way that looks like
    a PyTorch outage rather than an environment problem:

    ```
    ERROR: Could not find a version that satisfies the requirement torch==2.6.0
           (from versions: 2.4.0+cu124, 2.4.1+cu124)
    ```

    `--new-env` runs `conda create -n behavior python=3.10`, which installs **no pip**, so the
    script's `pip install` lines fall through to your system pip and install BEHAVIOR-1K into the
    system Python instead. 2.4.0 and 2.4.1 are simply the newest cu124 wheels built for that
    older interpreter. Create the environment yourself as in step 2 above — the `pip` in that
    `conda create` line is exactly what avoids this.

!!! note "Using an environment with a different name"
    Nothing here hardcodes `momasplat_gen`. Set `MOMASPLAT_ENV=<name>` and every command uses
    that environment; if the name does not exist, `momasplat` says so and lists the ones that do.

## 3. Install MoMaSplat

```bash
python install.py --dry-run    # what it would run, and what is missing -- changes nothing
python install.py
```

!!! note "`--dry-run` exits non-zero on a fresh clone, and that is correct"
    Run before you have installed anything, it reports every component as missing — kornia,
    pyceres, the model weights, `nerfbaselines`, `tyro`, ffmpeg — explains what each is needed
    for, and exits **1**, because that is the true answer to "is this installed?". It closes by
    telling you to run `python install.py`. Do not read it as a broken install; re-run it
    afterwards and a complete install exits 0.

It installs splatting, COLMAP, segmentation and object reconstruction into whichever
environment owns the interpreter you ran it with, applies our patches to the upstream
repositories we cannot fork, fetches the model weights (**~7.5 GB**: SAM-2 1.5 GB,
GroundingDINO 1.6 GB and the VGGT tracker 4.7 GB, which is the object stage's bundle
adjustment and the long one), and verifies each step. It stops at the first failure, because that
step's own error is the one worth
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
every config that carries one:

```bash
export MOMASPLAT_ROOT=/path/to/your/data
```

Leave it unset and the config's own `root:` is used. Point it at a directory that does not exist
and every command that reads your data stops immediately and says so — naming the variable, and
that you were the one who set it. `momasplat check` is the exception: it inspects the install, not
your data, so it passes either way.

`bin/momasplat` runs each command inside the environment for you, finding conda in the usual
places. If yours is elsewhere, either `conda activate momasplat_gen` first or set
`MOMASPLAT_CONDA=/path/to/bin/conda`.

## The second environment: policy learning

Training a policy on the generated demonstrations needs a second environment, and that is
unavoidable rather than untidy: the training repository pins `torch==2.7.0` while generation is
held at `2.6.0+cu124` by Isaac Sim. `--il` therefore installs without the generation constraint
file.

```bash
conda env create -f env/environment-il.yml      # creates momasplat_il
conda activate momasplat_il
python install.py --il
```

See [Policy learning](policy-learning.md).

---

When something here goes wrong, [Troubleshooting](troubleshooting.md) has the specific causes —
most of this stack fails quietly and surfaces hours later somewhere unrelated.
