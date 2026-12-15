# Pipeline

Twelve commands. Reconstruction runs once per capture; the rest run once per demonstration.

Commands that act on a *capture* take `--domain`, which names a config in `configs/`
(`new-variant` spells it `--recon`). Commands that act on a finished *run* — `verify`, `video`,
`status` — take `--run` instead, and `check` takes neither. Simulated and real captures use the
same commands.

## Reconstruction

Run these once per capture. The scene stage costs hours.

```bash
momasplat reconstruct --domain <config> --step prep      # raw h5 -> frames + merged video
momasplat reconstruct --domain <config> --step segment   # detect the object; stops for your check
momasplat reconstruct --domain <config> --step track     # track the mask through every frame
momasplat reconstruct --domain <config> --step scene     # scene COLMAP + Gaussian splat
momasplat scene-up    --domain <config>                  # scene vertical + metric scale
momasplat reconstruct --domain <config> --step object    # object reconstruction + alignment
momasplat new-variant --recon  <config> --demo <demo>   # write the generation config for it
```

`--step all` runs them in order, stopping at the mask check. `--force` clears a stage's outputs
before re-running it.

!!! tip "Answer the object question before paying for the splat"
    The scene step is COLMAP **then** a Gaussian splat, and the splat is nearly all of the time —
    hours, and about a day on a large capture. But the object stage's alignment needs only the
    COLMAP **model**, not the trained splat. So if what you want to know is whether your object
    reconstruction will come out, stop in between:

    ```yaml
    scene:
      skip: "gsplat,interpolation"   # COLMAP only
    ```

    Run `--step scene`, then `scene-up` and `--step object`, and look at the placement overlay.
    Delete that line and re-run `--step scene` to train the splat — it reuses the COLMAP model
    rather than rebuilding it. Generally: when a stage has a cheap half that decides whether the
    expensive half is worth running, find the flag that stops in between.

!!! warning "Two that are easy to miss"
    **`--step segment` stops on purpose.** Everything downstream inherits those masks, so look
    at them before running `track`.

    **Run `scene-up` after every scene reconstruction.** A new COLMAP is a new coordinate frame,
    so the `scene_up` and `scene_units_per_metre` in an existing config are stale even though
    nothing visible changed.

Long stages need to survive your shell closing:

```bash
setsid nohup bash -c 'momasplat reconstruct --domain <config> --step scene --gpu 0' \
  > scene.log 2>&1 < /dev/null & disown
```

## Per demonstration

```bash
momasplat bridge       --domain <domain> --variant <name> --demo <demo>
momasplat object-poses --domain <domain> --variant <name> --demo <demo>
momasplat generate     --domain <domain> --variant <name> --demo <demo> --samples 4 --gpu 0
momasplat verify       --run <run_name>
momasplat video        --run <run_name>
```

`--domain` is `sim` or `real` and names the *capture type*; your own reconstruction is the
`--variant`, written for you by `momasplat new-variant`. Leave `--variant` off and these read
the configs that ship with this repository, which point at our artefacts rather than yours. The
two must agree -- a variant is layered over the domain config, so the wrong domain applies the
other capture type's flags; `momasplat` refuses that rather than running it.

`object-poses` writes an overlay beside the object checkpoint — the recorded mask in green, the
placed model in red. **Look at it.** A score cannot tell you the model is a spray of blobs.

## Inspecting

```bash
momasplat demos  --domain <domain> --variant <name>   # which demos can be generated, and why not
momasplat status --run <run_name>                # a generation run
momasplat status --recon <config>                # a reconstruction, and where the hours go
momasplat show   --domain <domain> --variant <name>   # the fully resolved config
momasplat check                                  # is the install complete (see Install)
```

## Configuration

Configs layer: `base.yaml` → `<domain>.yaml` → `--variant <name>.yaml` → `--set key=value`.
Reconstruction uses `recon_base.yaml` → `recon_<domain>.yaml`.

```bash
export MOMASPLAT_ROOT=/path/to/your/data    # where captures and runs live
```

That is the only machine-specific value. `momasplat show` prints everything after layering, which
is the quickest way to see what a run will actually read.

### Environment variables

Everything here has a working default; these are the overrides.

| variable | default | what it does |
|---|---|---|
| `MOMASPLAT_ROOT` | the config's `root:` | where captures and runs live |
| `MOMASPLAT_ENV` | the active conda env | the environment every stage runs in; falls back to `momasplat_gen` |
| `MOMASPLAT_CONDA` | searched for | the conda binary, if it is somewhere unusual |
| `MOMASPLAT_NUM_THREADS` | 8 | thread cap for CPU stages; `-1` lifts it |
| `COLMAP_NUM_THREADS` | 16 | COLMAP's own cap. Wall-clock only, never the result |
| `MOMASPLAT_ALLOW_INPLACE` | unset | rebuild a tree that already holds a reconstruction |
| `MOMASPLAT_WANDB` | unset | log to wandb; off by default so no account is needed |
| `MOMASPLAT_STRICT_GAUGE` | unset | make the stale-gauge warning refuse instead of warn |
| `MOMASPLAT_OBS_MAX` | 35 | `object-poses`: drop rotations facing a bearing no camera saw |
| `MOMASPLAT_CORE_RADIUS_K` | 4 | `object-poses`: drop core gaussians beyond this many median radii |
| `MOMASPLAT_VERT_CUT` | −12 | `verify`: the signed vertical that calls a pose "gripper above" |
| `MOMASPLAT_UPRIGHT_PRIOR` | 1 | `object-poses`: `0` drops the upright prior (paper-faithful §6.3) |
| `MOMASPLAT_TRACEBACK` | unset | show the full traceback instead of a one-paragraph message |

## What each stage produces

| stage | writes | the number to check |
|---|---|---|
| prep | frames, `merged.mp4`, frame ranges | frame count matches the capture |
| segment | object masks | **look at them** |
| track | masks through every frame | no gaps mid-episode |
| scene | scene COLMAP + splat | median reprojection error; splat opacity |
| scene-up | scene vertical, metric scale | it refuses if the camera cloud is not planar |
| object | object reconstruction, alignment | cameras shared with the scene (needs ≥ 4) |
| new-variant | `configs/<name>.yaml` for your tree | that it did not warn about an inherited scale |
| object-poses | object trajectory | overlap against the recorded mask, plus the overlay |
| generate | novel-viewpoint demonstrations | coverage, gap, signed vertical — then look |
