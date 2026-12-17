# Troubleshooting

The failures that actually happen, and what to do. Most of this stack fails quietly and surfaces
somewhere unrelated, so the symptom you see is often not where the problem is.

!!! tip "Start here"
    ```bash
    conda activate momasplat_gen
    momasplat check
    ```
    `check` reports every component the pipeline imports and, for anything missing, what it is
    for. (`python3 install.py --check` does the same thing.)

    **Activate the environment first, for every command on this page.** On many machines a bare
    `python` is still Python 2, and these scripts are Python 3 — you would get a `SyntaxError`
    about an f-string, or about a non-ASCII character, neither of which has anything to do with
    your actual problem. `install.py` detects that and tells you; the smaller tools cannot,
    because Python 2 rejects the file before any check inside it can run.

## Installing

In roughly the order you would meet them.

### `Run 'conda init' before 'conda activate'`
Your shell has not been set up for conda, so the very first command of the install fails. Either
run `conda init bash` and open a new shell, or `source <your-conda>/etc/profile.d/conda.sh` in
the one you have. Shared machines often ship conda without this step.

### `No space left on device`, part-way through `setup.sh --dataset`
BEHAVIOR-1K's assets are **36 GB** and land near the end of a long install, after you have
stopped watching. Check free space before you start, not after `setup.sh` is running. Re-running
`setup.sh --dataset` resumes rather than starting over, and it streams straight to disk, so it
does not need room for a downloaded archive as well.

### `Terms not accepted. Installation cancelled.` from BEHAVIOR-1K's setup.sh
It asks you to accept three licences and reads one line from the terminal, so detached or under
`nohup` it sees end-of-file and exits in a second. Run it where you can type, or accept
explicitly — passing these flags *is* accepting those terms, so read them first
(`./setup.sh --help`):

```bash
./setup.sh --omnigibson --bddl --dataset --cuda-version 12.4 \
    --accept-conda-tos --accept-nvidia-eula --accept-dataset-tos
```

### `setup.sh` says torch 2.6.0 does not exist, offering only 2.4.0 and 2.4.1

You used `./setup.sh --new-env`. Do not — see the warning in
[step 2](install.md#2-install-the-simulator). That flag creates its environment without `pip`, so
every `pip install` in the script targets your **system** Python, and 2.4.x is the newest cu124
wheel built for it. The versions pip offers you name the interpreter it is installing into.

Delete the half-built environment (`conda env remove -n behavior`) and follow step 2 as written.

### After BEHAVIOR-1K, `torch.cuda.is_available()` is False
You skipped the pin in [step 2](install.md#2-install-the-simulator). `setup.sh` installs its own
pinned torch only under `--new-env`, so an environment you made yourself ends up on whatever
`isaacsim` resolves (measured on four clean runs: 2.14.1+cu130, whose wheels cannot drive
CUDA 12.x). Installing `torch==2.6.0+cu124` *before* `setup.sh` avoids this entirely — measured:
the pin survives that script untouched.

```bash
python install.py --fix-torch
```

### `No module named pip`, or packages land in the wrong environment
`conda create -n <env> python=3.10 -c conda-forge` installs python and nothing else, and
BEHAVIOR-1K's setup script calls a bare `pip` — which then uses another environment's and
installs there with no error.

```bash
conda install -n momasplat_gen -c conda-forge pip setuptools -y
```

### A stage dies on `No module named ...` or `No vendored gsplat checkout found`
`third_party/` is not populated. A plain `git clone` does not fetch submodules, and `--check`
reports this as one line rather than as a missing package:

```bash
git submodule update --init --recursive
```

### `--step segment` says the weights are not in this checkout
The SAM-2 and GroundingDINO weights live under `third_party/`, so they belong to the
**checkout**, not the environment — a second clone has a working environment and no weights.
[Install](install.md#4-install-momasplat) has the sizes.
`python install.py` fetches them; `--no-checkpoints` is what skips them.

### A run dies on `ModuleNotFoundError` for `tyro`, `splines`, `natsort` or `h5py` — minutes in, after the sampler
Direct imports an older `install.py` did not install, because the environment this was developed
in had acquired them transitively. `splines` is the instructive one: nothing in this repository
imports it, `nerfview` does, and nerfview's own packaging does not declare it — so pip reports
success and the gap only appears at runtime.

```bash
momasplat check
python3 tools/check_missing_deps.py
```

`check`'s `object splat loader` line catches this class now, and `check_missing_deps` walks every
import the pipeline runs, including the one loaded dynamically. If either names something, add it to the core dependency line in `tools/_install_impl.py`.

### A pinned version is installed and the wrong one still imports
In a conda environment, a pip pin on a package conda owns writes metadata beside conda's files
without replacing them — and pip reports success. Check the version that actually imports:

```bash
python -c "import numpy; print(numpy.__version__)"
conda install -p "$CONDA_PREFIX" "numpy<2"
```

Import it rather than running `pip show`, and let conda do the pin, since conda is what owns the
package. `numpy<2` matters here: numpy 2 breaks the pure-Python pycolmap that object splat training
imports.

### `momasplat: cannot find conda`
Activate the environment and run it again — that path needs no conda at all. Otherwise point the
wrapper at the binary with `MOMASPLAT_CONDA=/path/to/bin/conda`; a bare `conda` on your PATH is
often a shell *function*, which a script cannot see.

### `install.py --check` says a package comes from OUTSIDE this checkout
Something installed it from another directory, usually an editable install of a separate clone,
so the code you run is not the code in `third_party/`. Informational, and it does not fail the
check. To use this checkout's copy:

```bash
python -m pip install -e third_party/<repo> --no-deps
```

### The scene stage says `Missing sparse/cameras.bin`
Read `scene_colmap/sparse.log` first — the real error is usually that the COLMAP binary could not
start, which it reports only there. It needs `libfaiss` and `libopenimageio`, and neither is
pulled in automatically.

### `merged.mp4` is missing, hours after prep "succeeded"
A missing or broken ffmpeg makes prep print an error and still exit 0, and the scene stage then
requires the file that was never written. Two different cases:

```bash
ffmpeg -version
conda install -c conda-forge ffmpeg
conda install -c conda-forge "libsystemd0=257.13"
```

The first line tells you which case you are in: no ffmpeg at all wants the second command; an
ffmpeg that starts but prints a GLIBC error wants the third.

### `ImportError: cannot import name 'SceneManager'` from pycolmap
Two different packages are both called `pycolmap` and this pipeline needs both: the compiled
bindings, and a pure-Python one that reports its version as `0.0.1`. That `0.0.1` is not a stub —
"fixing" it to 3.10.0 is what broke generation here.

### The object stage dies on `GLIBC_2.34 not found`
`open3d` does not import on an older system. Nothing in reconstruction needs it, so this is
survivable — but the import guard has to catch `Exception`, not `ImportError`, because a failing
`dlopen` raises `OSError`.

## CUDA extension builds

Four packages compile against CUDA — `fused-ssim`, the WildGaussians rasteriser, `simple_knn` and
curobo. **`install.py` handles every failure below**, so you see them when you build the toolkit
by hand, change torch, or build somewhere without a GPU. After fixing any of them,
`python install.py --rebuild`.

### `ld: cannot find -lcudart`
The toolkit is not missing. `cuda-cudart-dev` ships `lib/libcudart.so` as a symlink to one exact
patch version, and if `cuda-cudart` is a different minor that symlink dangles. Pin all four to
the same minor:

```bash
readlink -e "$CONDA_PREFIX/lib/libcudart.so"
conda install -p "$CONDA_PREFIX" -c nvidia -y \
    cuda-nvcc=12.4 cuda-cudart-dev=12.4 cuda-cudart=12.4 cuda-cccl=12.4
```

`readlink` prints nothing if that symlink is dangling, which is the confirmation.

### `OSError: CUDA_HOME environment variable is not set`
These need a toolkit, not just a driver, so this means `CUDA_HOME` points somewhere without a
`bin/nvcc`. 12.4 to match the `torch==2.6.0+cu124` pin; `--check` reports it as
*CUDA toolkit (nvcc)*.

```bash
conda install -p "$CONDA_PREFIX" -c nvidia cuda-nvcc=12.4 cuda-cudart-dev=12.4 -y
```

### `The detected CUDA version (12.4) mismatches the version that was used to compile PyTorch (13.0)`
The 13.0 is not your environment's torch. These packages ask for an unpinned `torch` at *build*
time, and pip's constraint file does not reach inside the throwaway environment it builds them in
— so pip downloads whatever PyPI calls newest and compiles against that. They have to be built
against the torch already installed, which is the whole point of a torch extension:

```bash
pip install --no-build-isolation --no-deps -e third_party/fused-ssim
```

### `fatal error: nv/target: No such file or directory`
Probably installed, just not where nvcc looks: conda's CUDA packages put headers under
`targets/<arch>/include` and only some versions also expose them in `include/`. The cause is a
toolkit pinned only in part — `cuda-nvcc` at 12.4 with `cuda-cccl` left to resolve to 12.9.

```bash
find "$CONDA_PREFIX" -path "*nv/target"
export CPATH="$CONDA_PREFIX/targets/x86_64-linux/include:$CPATH"
conda install -p "$CONDA_PREFIX" -c nvidia cuda-cccl=12.4 -y
```

### `fatal error: cusparse.h` (or `cublas.h`, `cusolverDn.h`)
Installed, but not on the include path — torch ships these headers inside its own `nvidia-*`
wheels, under `site-packages/nvidia/<lib>/include`, which no compiler searches. Prefer them over
conda's `libcusparse-dev`: they are the headers your torch was built against.

```bash
export CPATH="$(ls -d "$(python -c 'import sysconfig;print(sysconfig.get_paths()["purelib"])')"/nvidia/*/include 2>/dev/null | paste -sd:):$CPATH"
```

The glob matters: an earlier version of this line listed `site-packages/nvidia/` with
`os.listdir` and so put `nvidia/__init__.py/include` and `nvidia/__pycache__/include` on CPATH
(14 entries where 12 are real), and it raised `FileNotFoundError` outright when that directory
did not exist — which is exactly the environment where you would be reading this. The glob
cannot match a file, and prints nothing instead of failing. If it prints nothing, your torch did
not come from the `nvidia-*` wheels and this is not your problem.

### `IndexError: list index out of range`, deep inside torch
No GPU is visible, so torch cannot tell which architectures to build for — it enumerates visible
devices and then indexes an empty list. A login node, a build host, or a container started
without `--gpus` all look like this. Name the architectures yourself:

```bash
export TORCH_CUDA_ARCH_LIST="7.5;8.0;8.6;8.9+PTX"
```

Leave it unset when there *is* a GPU: auto-detection then builds for your card only, which is
much faster.

### GroundingDINO fails to build, blaming the torch constraint
Its `setup.py` shells out to `pip install torch`, which under build isolation is a fresh resolve
the constraint correctly blocks. It needs `--no-build-isolation`.

## Running

### A run produced only the origin pose, and exited 0
The sampler accepted none of its draws. That still renders the origin and writes one `.h5`, so
it looks like a thin success. `status` prints the rejection histogram and what the dominant
reason means:

```bash
momasplat status --run <run_name>
```

It prints something like *"0 of 80 draws accepted"* and the reason:

- **`yaw_clip`** — the base yaw is drawn from ±`base_yaw_perturb_deg` and refused beyond
  `yaw_clip_deg`, so a wider draw than the gate wastes that fraction of every run. Set them
  equal; `generate` warns when they disagree.
- **the object is out of arm reach** — reported first when it applies, and no envelope fixes it.
  Rebuild the bridge: `momasplat bridge --domain <d> --variant <v> --demo <demo>`, which takes
  the metric scale from the config and the frame offset from the tree. Score it with `--check`
  before and after.
- **`proj_uv` / `h1_prac`** — the object projected outside the allowed window, or the head could
  not be aimed at it within its joint limits.

Expect roughly one usable novel viewpoint in three even when everything is right, and note that
widening the envelope yields *less*: candidates become unreachable and are dropped after their
IK has run.

### COLMAP takes the whole machine
It will use every core — measured here at 57 of 64. The scene stage caps it at 16 threads; change
it with `COLMAP_NUM_THREADS`. Wall-clock only, never the reconstruction.

### The splat renders black
Checkpoints taken before `densify_until_iter` land right after an opacity reset and are nearly
transparent. Only checkpoints at or after it are usable. `scripts/check_splat_health.py` reads
the stored opacities without a GPU, and generation refuses a collapsed one.

### A generated pose looks wrong but every number passed
Three gates have to hold together, and each one alone has passed visibly broken output:

| gate | passes when | why it alone is not enough |
|---|---|---|
| robot coverage | ≤ 1.4× the origin's | above that the arm fills the frame, every pixel is near it, and the gap cannot fail |
| gap ÷ object radius | ≤ 0.5 | in the 0.5–1.0 band every pose looked at had the fingers *beside* the object |
| signed vertical | ≥ −12 px | the unsigned gap ranks a gripper floating over the cap *better* than a good pose |

`momasplat verify` reports all three. A gap in the 0.5–1.0 band is counted as needing eyes, not
as a pass, and when the arm fills the frame it says "cannot judge" rather than guessing. Then
look at it.

### The object renders somewhere other than the object
A good placement score does not mean a good render — they are scored through different cameras.
`scripts/check_object_poses.py --overlay out.jpg` scores the trajectory the way the compositor
consumes it and draws the recorded mask against the placed model.

### The object placement is poor and the reconstruction looks fine
Suspect `scene_up` before the reconstruction. A wrong scene vertical produces symptoms that all
look like a bad object model. `momasplat scene-up` derives it and refuses rather than guessing;
`momasplat object-poses` then checks it against the image on every run.

### `returned non-zero exit status 139` and no demos were written
The GPU filled up. `139` is a segfault: the IK phase raises `OutOfMemoryError` inside curobo and
Isaac then crashes, so the status says nothing about memory and the traceback names the parent
process rather than the cause. A lane needs about 20 GB free through IK. Generation now checks
this before it starts and names a card with room, so you should only meet this if something else
took the card mid-run.

```bash
nvidia-smi --query-gpu=index,memory.free --format=csv
```

Re-run on a card with room. Nothing is wrong with your install — the run never got going.

### Isaac segfaults at the end of a run
Benign, and not the same thing as the entry above — this one is at teardown *after* the last
pose, so the frames are already on disk and the demos are written.

### `ModuleNotFoundError: No module named 'detect_outliers'` at the end of the scene stage
Your `third_party/object-gsplat` is older than the checkout. The splat is already saved when
this happens, so you do not need to retrain — update and re-run the poses step.

```bash
git submodule update --init --recursive
momasplat reconstruct --domain <config> --step poses
```

## Still stuck?

[`AGENTS_REF.md`](https://github.com/arnavbalaji/momasplat/blob/main/AGENTS_REF.md) in the
repository is the long-form version: every failure mode, what caused it, and the measurement
that settled it. It is written to be handed to a coding agent — if you are using one, give it
that file. Otherwise, open an issue — include your OS, GPU and driver version, the output of
`momasplat check`, and the exact command with its traceback. `MOMASPLAT_TRACEBACK=1` gives the
full traceback instead of the one-paragraph message.
