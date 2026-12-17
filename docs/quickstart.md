# Quickstart

From raw recordings to a generated demonstration. Assumes [Install](install.md) is done.

## 1. Check the install

```bash
conda activate momasplat_gen
export PATH="$PWD/bin:$PATH"

momasplat check
export MOMASPLAT_ROOT=/path/to/your/data
```

Run the `export PATH` once, from the repository root. `MOMASPLAT_ROOT` is where captures and run
outputs live; every config inherits it.

## 2. Stage the capture

Two things go in `$MOMASPLAT_ROOT/runs/<name>/raw/` — the recordings as `demo_*.h5` (symlinks are
fine) and a `metadata.json` saying which are navigation clips:

```json
{"demos": {"demo_0": {"task_type": "nav"}, "demo_1": {"task_type": "man"}},
 "nav": ["demo_0"], "man": ["demo_1"]}
```

Both schemas, because different stages read different ones. Navigation demos are not optional —
the object stage needs them for scale, and the object-to-scene bridge for shared cameras.

Then copy a `configs/recon_*.yaml` for your capture. Six keys are yours, and three of them give a
wrong result rather than an error if left at someone else's values:

| key | |
|---|---|
| `raw_h5`, `input_dir` | where the capture is, and where prep writes |
| `domain` | `sim` or `real` |
| **`class_name`** | the text prompt GroundingDINO segments with — `"milk bottle"` here |
| **`source_bgr`** | `true` for real recordings, `false` for simulated. Wrong, and red and blue swap through every stage |
| **`intrinsics`** | your camera. A focal even a few percent off badly degrades the scene splat |

Stage manipulation demos **across viewpoints**. A capture sampled from one parked position gives
an object model with no angular baseline, whatever else you do.

## 3. Reconstruct the capture

Once per capture. The scene stage takes hours — run it detached.

```bash
momasplat reconstruct --domain <config> --step prep
momasplat reconstruct --domain <config> --step segment
momasplat reconstruct --domain <config> --step track
momasplat reconstruct --domain <config> --step scene --gpu 0
momasplat reconstruct --domain <config> --step object
```

`segment` stops on purpose. Look at the masks before running `track`.

## 4. Point generation at your tree

`reconstruct` builds a tree; `generate` reads a *generation* config. This writes one for you,
resolving every path from the reconstruction config and checking it is on disk:

```bash
momasplat new-variant --recon <config> --demo <demo>
```

It writes `configs/<name>.yaml`, derives the scene vertical and scale where it can, and opens the
file with the exact command to use it. `--dry-run` prints it without writing; `--name` defaults
to the reconstruction config's own name.

Everything after this takes `--variant <name>` — without it you are running against *our*
configs. `--domain` is the capture type, `sim` or `real`, and must match your reconstruction
config; `momasplat` refuses a mismatch.

??? note "`new-variant` couldn't derive the scene vertical? Click here"
    `scene-up` works on simulated captures only, because a simulator records the camera pose
    directly and a real capture does not. On a real capture set `scene_up` and
    `scene_units_per_metre` yourself, then check them against the angle `object-poses` prints on
    every run. Do not guess your way past the refusal — a wrong vertical looks exactly like a bad
    object model
    ([why](troubleshooting.md#the-object-placement-is-poor-and-the-reconstruction-looks-fine)).

## 5. Place the object

```bash
momasplat bridge       --domain <domain> --variant <name> --demo <demo>
momasplat object-poses --domain <domain> --variant <name> --demo <demo>
```

`bridge` derives the frame offset and the metric scale and prints each with its source;
`--offset` and `--scale` override them. Read what it prints — a wrong offset is silent.

`object-poses` prints an overlap score and writes an overlay, recorded mask green and placed
model red. Look at it before going further.

## 6. Generate

```bash
momasplat generate --domain <domain> --variant <name> --demo <demo> --samples 4 --gpu 0
momasplat verify   --run <run_name>
momasplat video    --run <run_name>
```

Expect roughly **one usable novel viewpoint in three**. Sampling more and scoring them beats
predicting which will be good.

## What to check as you go

| after | check |
|---|---|
| segment | the masks — everything downstream inherits them |
| scene | the splat is not opacity-collapsed (generation refuses one that is) |
| new-variant | that it derived the scene vertical and scale rather than inheriting them |
| bridge | the frame offset and the scale it printed, and where each came from |
| object-poses | the overlap score, and the overlay image |
| generate | `verify`'s three gates, then watch one video |

[Pipeline](pipeline.md) has every command and what each stage writes.
