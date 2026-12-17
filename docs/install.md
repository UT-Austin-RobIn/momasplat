# Installation

## Prerequisites

- **Conda**, with `conda activate` working in your shell.
- **One CUDA GPU.** Generation holds about 19 GB of it, so a 48 GB card fits two runs at once.
- **About 70 GB of disk.** Measured on a real install: the environment with Isaac ~24 GB,
  BEHAVIOR-1K's assets **36 GB**, our model weights 7.5 GB, the clone ~3 GB. Your own captures
  and run outputs dwarf all of it.
- Whatever **Isaac Sim** needs — [BEHAVIOR-1K](https://github.com/StanfordVL/BEHAVIOR-1K)
  documents that.

!!! warning "Sort out Isaac Sim first"
    It is the only hard part of this install and it does not work on every machine, so settle it
    before anything else if you are still choosing hardware.

    If it will not install you are not stuck. Isaac is used by one step only — the inverse
    kinematics inside generation — and all of reconstruction runs without it. See
    [`notes/second-machine.md`](https://github.com/arnavbalaji/momasplat/blob/main/notes/second-machine.md).

## 1. Clone the repository

```bash
git clone --recurse-submodules https://github.com/arnavbalaji/momasplat.git
cd momasplat
export PATH="$PWD/bin:$PATH"
```

The `export` lets you run `momasplat` from any directory.

The pipeline lives in `third_party/` as twelve submodules, so `--recurse-submodules` is not
optional — a plain clone leaves them empty.

??? note "Submodules empty? Already cloned without `--recurse-submodules`?"
    ```bash
    git submodule update --init --recursive
    ```

## 2. Install the simulator

Isaac Sim and OmniGibson own their own install, and BEHAVIOR-1K's script does it. Make the
environment yourself so it has the name the rest of this uses, pin torch, then let that script
fill in the rest.

```bash
conda create -n momasplat_gen python=3.10 pip setuptools -c conda-forge -y
conda activate momasplat_gen

python -m pip install torch==2.6.0+cu124 torchvision==0.21.0+cu124 \
    --index-url https://download.pytorch.org/whl/cu124

cd third_party/BEHAVIOR-1K
./setup.sh --omnigibson --bddl --dataset --cuda-version 12.4
cd ../..
```

Two things there are load-bearing. `pip` has to be on the `conda create` line, or the setup
script's bare `pip` installs into some other environment without saying so. And torch has to be
pinned *before* `setup.sh` runs, or you end up on a build that cannot see your GPU.

`--bddl` is not optional, `--omnigibson` refuses without it. `--dataset` downloads the Tiago
assets that generation renders. Add `--accept-conda-tos --accept-nvidia-eula
--accept-dataset-tos` to run it unattended.

!!! warning "Do not use `setup.sh --new-env`"
    BEHAVIOR-1K's README offers it. It creates an environment with no pip, so the script installs
    into your system Python instead — [what that looks like](troubleshooting.md#installing).

Check torch survived:

```bash
python -c "import omnigibson, torch; print(torch.__version__, torch.cuda.is_available())"
```

Expect **`2.6.0+cu124 True`**. That means the pin held — go straight to step 3.

??? warning "Didn't print that? Click here"
    You skipped the torch pin above. This repairs it, and is safe to run after Isaac is already
    installed:

    ```bash
    python install.py --fix-torch
    ```

??? note "Want a different environment name?"
    Nothing hardcodes `momasplat_gen`. Set `MOMASPLAT_ENV=<name>` and every command follows it.

## 3. Install MoMaSplat

```bash
python install.py --dry-run
python install.py
```

`--dry-run` lists what it would install and changes nothing. On a fresh clone it reports
everything as missing and exits 1 — that is the true answer, not a broken install.

`install.py` installs splatting, COLMAP, segmentation and object reconstruction, patches the
upstream repositories we cannot fork, and fetches **~7.5 GB** of model weights (SAM-2 1.5 GB,
GroundingDINO 1.6 GB, VGGT tracker 4.7 GB). It stops at the first failure, and skips whatever
already succeeded when you run it again.

- Every `pip install` is constrained to `torch==2.6.0+cu124`. `transformers`, `timm` and
  `kornia` will each pull a newer torch, which breaks Isaac and gsplat.
- **Four steps compile CUDA extensions**, a few minutes each with no output. They are skipped
  once they import; `--rebuild` forces them, which you need after any torch change.
- Those builds want a CUDA *toolkit*, not just a driver. With no system `nvcc`, `install.py`
  installs one at 12.4 and exports `CUDA_HOME` — set `CUDA_HOME` yourself to use your own. If
  you install the toolkit by hand, pin all four CUDA packages to the same minor version, or
  every build fails at the link step.
- `--no-checkpoints` skips the weights.
- A machine with no GPU is fine; `install.py` sets `TORCH_CUDA_ARCH_LIST` itself.

## 4. Check the install

```bash
momasplat check
```

It reports every component the pipeline imports and, for anything missing, what it is for. A
clean run prints *"Everything the pipeline imports is present."*

Then run one small thing end to end before trusting a batch — a few demos through `prep` and
`segment`, and **look at the masks**.

## Where your data lives

Every config inherits one `root:`, the directory holding your captures and run outputs. It is
the only value that cannot be right on two different machines, so set it once rather than
editing every config:

```bash
export MOMASPLAT_ROOT=/path/to/your/data
```

Leave it unset and the config's own `root:` is used.

## The second environment: policy learning

Training needs a second environment, and that is unavoidable rather than untidy: the training
repository pins `torch==2.7.0` while generation is held at `2.6.0+cu124` by Isaac Sim.

```bash
conda env create -f env/environment-il.yml
conda activate momasplat_il
python install.py --il
```

See [Policy learning](policy-learning.md).

---

When something here goes wrong, [Troubleshooting](troubleshooting.md) has the specific causes.
