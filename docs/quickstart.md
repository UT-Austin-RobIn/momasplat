# Quickstart

From raw recordings to a generated demonstration. Assumes [Install](install.md) is done.

## 1. Check the install

```bash
conda activate momasplat_gen
export PATH="$PWD/bin:$PATH"       # once, from the repository root

momasplat check                    # is anything missing, and what for
export MOMASPLAT_ROOT=/path/to/your/data
```

`MOMASPLAT_ROOT` is where captures and run outputs live. Every config inherits it.

!!! note "`momasplat demos` comes later"
    It lists the demos that have an object trajectory, so it needs a finished reconstruction —
    the shipped configs name ours, not yours. Run it after the object stage; it will tell you so if
    you run it before.

## 2. Stage the capture

Two things go in `$MOMASPLAT_ROOT/runs/<name>/raw/` — the recordings as `demo_*.h5` (symlinks are
fine) and a `metadata.json` saying which are navigation clips:

```json
{"demos": {"demo_0": {"task_type": "nav"}, "demo_1": {"task_type": "man"}},
 "nav": ["demo_0"], "man": ["demo_1"]}
```

Both schemas, because different stages read different ones. Navigation demos are not optional:
the object stage needs them for scale and the object-to-scene bridge needs them for shared
cameras. `prep` refuses and says so if either is missing.

Then copy a `configs/recon_*.yaml` for your capture. Six keys are yours, and three of them
produce a wrong result rather than an error if left at someone else's values:

| key | |
|---|---|
| `raw_h5`, `input_dir` | where the capture is and where prep writes |
| `domain` | `sim` or `real` |
| **`class_name`** | the text prompt GroundingDINO segments with — `"milk bottle"` here |
| **`source_bgr`** | `true` for real recordings, `false` for simulated. Wrong, and red and blue swap through every stage |
| **`intrinsics`** | your camera. A focal 3% off cost this project 4.9 dB of scene quality and 16 hours of training |

Stage manipulation demos **across viewpoints** — a capture sampled from one parked position
gives an object model with no angular baseline, whatever else you do.

## 3. Reconstruct the capture

Once per capture. The scene stage takes hours — run it detached.

```bash
momasplat reconstruct --domain <config> --step prep
momasplat reconstruct --domain <config> --step segment    # stops; look at the masks
momasplat reconstruct --domain <config> --step track
momasplat reconstruct --domain <config> --step scene --gpu 0
momasplat reconstruct --domain <config> --step object
```

## 4. Point generation at your tree

`reconstruct` builds a tree; `generate` reads a *generation* config. One command writes that
config for you, resolving every path from the reconstruction config and checking it is on disk:

```bash
momasplat new-variant --recon <config> --demo demo_8       # writes configs/<name>.yaml
```

It derives the scene vertical and scale where it can, picks a scene checkpoint that is not
opacity-collapsed, and names anything a later stage has not written yet instead of omitting it
silently. `--dry-run` prints the config without writing it.

`--name` sets the variant name and defaults to the reconstruction config's own, so `<name>` below
is `<config>` unless you pass it. The config it writes opens with the exact command to use it
with — domain, variant and demo already filled in.

### The scene vertical, if `new-variant` could not derive it

`new-variant` runs the same derivation as `momasplat scene-up --domain <config>`, which you can
also run on its own to see the reasoning. **It works on simulated captures only** and refuses
with its reasons on a real one: a simulator records the camera pose directly (`obs/cam_pose`)
while a real capture records the base and head joints and the camera comes from forward
kinematics, and the frame-block mapping it uses to pick nav frames was measured on sim.

On a real capture, put `scene_up` and `scene_units_per_metre` in the generation config yourself
and check them with the angle `object-poses` prints — it compares your vertical against the
direction the recorded object stands in the image, which needs no ground truth. Do not guess the
mapping to get past the refusal: a `scene_up` tens of degrees wrong is the defect that cost this
project a placement score of 0.392 against a normal 0.76, and nothing downstream can tell you it
is wrong.

Everything after this takes `--variant <name>`. Without it you are running against *our*
configs, not yours. `--domain` is the *capture type*, `sim` or `real`, and must match the one in
your reconstruction config: a variant is layered over the domain, so the wrong one applies the
other capture type's sampler branch and head calibration. `new-variant` records the domain in the
config and `momasplat` refuses the mismatch.

## 5. Place the object

```bash
momasplat bridge       --domain <domain> --variant <name> --demo demo_8
momasplat object-poses --domain <domain> --variant <name> --demo demo_8
```

`bridge` needs two numbers and derives both, printing each with its source: the frame offset from
`global_start_end_frames.json`, and the metric scale from the `scene_units_per_metre` that
`new-variant` wrote into your config. Override either with `--offset` / `--scale` if you have
measured your own — and read what it prints, because a wrong offset is silent and the scale is
specific to one reconstruction.

`object-poses` prints an overlap score and writes an overlay — recorded mask green, placed model
red. Look at it before going further.

## 6. Generate

```bash
momasplat generate --domain <domain> --variant <name> --demo demo_8 --samples 4 --gpu 0
momasplat verify   --run <run_name>
momasplat video    --run <run_name>
```

Expect roughly **one usable novel viewpoint in three**. Sampling more and scoring them is more
reliable than predicting which will be good.

## What to check as you go

| after | check |
|---|---|
| segment | the masks — everything downstream inherits them |
| scene | the splat is not opacity-collapsed (generation refuses one that is) |
| new-variant | that it derived the scene vertical rather than inheriting one, and did not warn about an inherited `scene_units_per_metre` — both numbers are specific to one reconstruction |
| scene-up | if you ran it yourself: that it did not refuse. On a **simulated** capture a refusal means the nav camera cloud is not planar, and the usual cause is a wrong COLMAP camera. On a **real** capture it refuses outright and says so — set the two values by hand |
| bridge | the frame offset and the scale it printed, and which source each came from |
| object-poses | the overlap score, and the overlay image |
| generate | `verify`'s three gates, then watch one video |

[Pipeline](pipeline.md) has every command and what each stage writes.
