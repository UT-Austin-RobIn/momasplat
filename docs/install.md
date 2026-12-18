# Installation

## Prerequisites

- Conda / Miniconda
- One CUDA GPU, and about 70 GB of disk
- For Isaac Sim's own prerequisites, refer to the
  [BEHAVIOR-1K](https://github.com/StanfordVL/BEHAVIOR-1K) documentation

Isaac Sim is the only hard part of this install, and it does not work on every machine. If it
will not install you are not stuck: everything except `generate` runs without it, and
[step 2](#2-install-the-simulator) says what to skip.

## 1. Clone the repository

```bash
git clone --recurse-submodules https://github.com/UT-Austin-RobIn/momasplat.git
cd momasplat
export PATH="$PWD/bin:$PATH"
```

The pipeline lives in `third_party/` as twelve submodules, so a plain clone leaves them empty.

??? note "Already cloned without `--recurse-submodules`?"
    ```bash
    git submodule update --init --recursive
    ```

## 2. Install the simulator

```bash
# Keep `pip` on this line. setup.sh calls bare `pip`, and an environment without one installs
# into your system Python instead. Same reason not to use `setup.sh --new-env`.
conda create -n momasplat_gen python=3.10 pip setuptools -c conda-forge -y
conda activate momasplat_gen

# Pin torch before setup.sh, or you land on a build that cannot see your GPU.
python -m pip install torch==2.6.0+cu124 torchvision==0.21.0+cu124 \
    --index-url https://download.pytorch.org/whl/cu124

cd third_party/BEHAVIOR-1K
./setup.sh --omnigibson --bddl --dataset --cuda-version 12.4
cd ../..
```

??? note "Can't install Isaac Sim? You can still run everything except `generate`"
    Isaac is reached by one step: the inverse kinematics inside `generate`. Reconstruction,
    `bridge`, `object-poses`, `verify` and `video` all run without it.

    Skip the `setup.sh` block above and carry on from step 4. `momasplat check` will report
    `omnigibson` as the only thing missing.

## 3. Check torch survived

```bash
python -c "import omnigibson, torch; print(torch.__version__, torch.cuda.is_available())"
```

Expect **`2.6.0+cu124 True`**. That means the pin held — go straight to step 4.

??? warning "Didn't print that? Click here"
    You skipped the torch pin above. This repairs it, and is safe to run after Isaac is already
    installed:

    ```bash
    python install.py --fix-torch
    ```

## 4. Install MoMaSplat

```bash
python install.py
```

It installs splatting, COLMAP, segmentation and object reconstruction, patches the upstream
repositories we cannot fork, and fetches **~7.5 GB** of model weights. It stops at the first
failure, and skips whatever already succeeded when you run it again.

??? note "Options, and what it needs"
    - Every `pip install` is constrained to `torch==2.6.0+cu124`. `transformers`, `timm` and
      `kornia` will each pull a newer torch, which breaks Isaac and gsplat.
    - **Four steps compile CUDA extensions**, a few minutes each with no output. They are
      skipped once they import; `--rebuild` forces them, which you need after any torch change.
    - Those builds want a CUDA *toolkit*, not just a driver. With no system `nvcc`, `install.py`
      installs one at 12.4 and exports `CUDA_HOME`. If you install the toolkit by hand, pin all
      four CUDA packages to the same minor version, or every build fails at the link step.
    - `--no-checkpoints` skips the model weights.
    - `--dry-run` previews every command without running any of them. On a fresh clone it
      reports everything missing and exits 1, which is the correct answer before you have
      installed anything.
    - A machine with no GPU is fine; `install.py` sets `TORCH_CUDA_ARCH_LIST` itself.

## 5. Verify the install

```bash
momasplat check
```

A clean run prints *"Everything the pipeline imports is present."* Otherwise it names each
missing component and what it is needed for.

??? note "Want a different environment name?"
    Nothing hardcodes `momasplat_gen`. Set `MOMASPLAT_ENV=<name>` and every command follows it.

## 6. Point it at your data

```bash
export MOMASPLAT_ROOT=/path/to/your/data
```

The directory holding your captures and run outputs. Every config inherits it; leave it unset
and the config's own `root:` is used.

## 7. The policy-learning environment (optional)

Training needs a second environment, because the training repository pins `torch==2.7.0` while
generation is held at `2.6.0+cu124` by Isaac Sim.

```bash
conda env create -f env/environment-il.yml
conda activate momasplat_il
python install.py --il
```

Then head to the [Quickstart](quickstart.md), or [Policy learning](policy-learning.md) for
training. When something goes wrong, [Troubleshooting](troubleshooting.md) has the specific
causes.
