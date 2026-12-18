# Implementation notes

The long-form reasoning behind the code in `momasplat/`: what was measured, what it
was measured against, and which hypotheses were killed. It lives here rather than
inline so the source stays readable, and it is kept in full because this project has
re-made the same mistakes more than once and the numbers are the only defence.

Each entry names the file and the function it was lifted from. The code carries a
one-line summary and points here.

## `object_poses.py` — `_support_plane_placement()`

*Take only the DEPTH from the triangulation -- that is what camera*

```text
Take only the DEPTH from the triangulation -- that is what camera parallax actually
measures -- and keep the base ON THE MASK-BOTTOM RAY, so the model's bottom lands on
the mask bottom while solve_H() puts its top on the mask top. Both ends then match
the recorded silhouette, which is what paper 6.3's placement-by-mask asks for.
The previous form, `base = Pt - 0.5*H*up`, treated the triangulated point as the
object's MID-HEIGHT. It is the mask CENTROID, and a bottle's centroid sits below its
mid-height because the body is fat and the neck is thin -- so H came out too large
and the model hung below the object. MEASURED on sim demo_8: the placed model
projected 498 px against a 391 px recorded mask (1.27x) and rendered 1.50x too tall.
```

## `object_poses.py` — `_support_plane_placement()`

*Drop far outliers before anything measures this cloud*

```text
Drop far outliers before anything measures this cloud. Every extent taken from `core`
-- the height scale_for() solves, the long axis, the projected silhouette -- is inflated
by a handful of high-opacity Gaussians a long way from the object, and the 1-99 percentile
spread scale_for() uses cannot see past them when they are ~1% of the model.

MEASURED on the real tree's paper-faithful object model (`iou_threshold: 0.8`): 1.1% of
its core reaches radius 400 where the object itself spans ~1.3, so the bottle read as
6.22 units tall instead of 2.36, the solved scale came out 3.9x too small, and the
placement scored IoU 0.005 with every candidate rotation inside 0.003 of every other --
the signature of a model that cannot match the mask at any orientation.

The cut is calibrated to be a NO-OP on the models that already place well rather than
argued for on the broken one: it drops EXACTLY ZERO Gaussians from the shipped real
(IoU 0.5) and sim_scratch_v2 object models, whose cores reach 2.3x and 3.8x their own
median radius, and 1.1% from the IoU 0.8 model, taking its height to 2.363 against the
working arm's 2.309 -- two reconstructions agreeing on the object's size, which is the
corroboration that 2.3 is right and 6.2 was the artefact.
```

## `object_poses.py` — `_support_plane_placement()`

*Solve the scale per candidate rotation, not once on the unrotated*

```text
Solve the scale per candidate rotation, not once on the unrotated model. The model's
extent along the scene vertical equals the object's height only if its long axis is
already vertical; the upright prior below then rotates the long axis onto the vertical,
so a single scale would size a tilted model by its foreshortened projection and stand it
up inflated by 1/cos(tilt). Near-vertical models hide this; a 74-deg tilt inflated one
bottle from 27 cm to 69 cm.
```

## `object_poses.py` — `_support_plane_placement()`

*The upright prior (see notes/deviations.md)*

```text
The upright prior (see notes/deviations.md). This placement fixes position and scale but
inherits rotation from the 6.3 Sim(3), so a capture whose 6.3 rotation is wrong cannot be
rescued by sliding the model at any position. The object stands on a surface, so its long
axis should be vertical.

It is selected, not assumed: the identity rotation is among the candidates and the winner
is whichever scores best against the recorded mask, so this never overrides a 6.3 rotation
that was already right. The winner goes into T_WO_ref rather than the checkpoint -- the
renderer applies T_WO to the whole splat, so Gaussian orientations come along and no
quaternion surgery is needed.
```

## `object_poses.py` — `_support_plane_placement()`

*MOMASPLAT_UPRIGHT_PRIOR=0 drops the prior entirely, leaving the*

```text
MOMASPLAT_UPRIGHT_PRIOR=0 drops the prior entirely, leaving the 6.3 rotation as the only
candidate -- i.e. paper-faithful §6.3, with no prior of ours. It is a switch rather than a
paragraph because whether the prior is load-bearing depends on the reconstruction, and the
only way to find out on YOUR capture is to run it both ways and compare the two IoUs.
MEASURED 2026-12-03, placement IoU vs the RECORDED mask, one variable changed:
    real demo_59 (real_scratch)    prior ON 0.899   prior OFF 0.899   -> INERT here
    sim  demo_8  (scratch_sim_v2)  prior ON 0.838   prior OFF 0.775   -> LOAD-BEARING
So it earns its place on sim and does nothing on real, which is why it stays ON by
default and is a switch rather than a removal. Do not generalise either row: whether the
prior helps is a property of how good that tree's 6.3 rotation already is.
```

## `object_poses.py` — `_support_plane_placement()`

*---- THE OBJECT IS ONLY DEFINED FROM THE BEARINGS ITS*

```text
---- THE OBJECT IS ONLY DEFINED FROM THE BEARINGS ITS RECONSTRUCTION SAW. ----
The upright prior is free to spin a near-axisymmetric object about the vertical, and the
silhouette cannot object -- every yaw of a bottle has nearly the same outline. So the
search will happily pick a yaw that turns an UNOBSERVED face toward the renderer, which
renders as a smear while scoring WELL on IoU. MEASURED on sim demo_8: the yaw the
silhouette picked put the render camera 74.2 deg from the nearest object-BA camera, with
ZERO cameras within 25 deg, and rendered a smear; the yaw 80 deg away sat 13.0 deg out
with 79 cameras within 25 deg and rendered a clean bottle. The IoU preferred the smear
(0.776 vs 0.591) -- the inverted ranking this project keeps meeting.
The envelope needs no ground truth and no known-good tree: it is the reconstruction's own
cameras, in the frame the model is stored in.
```

## `object_poses.py` — `_support_plane_placement()`

*A bottle is nearly a body of revolution, so MANY yaws give almost*

```text
A bottle is nearly a body of revolution, so MANY yaws give almost the same silhouette --
the IoU cannot tell them apart, and it happily picks one that shows a side of the model
the capture never saw properly, which renders as a smear. Colour can tell them apart:
the bottle carries distinct bands. Score each candidate against the RECORDED FRAME, which
is this project's standing non-circular test, using the splat's own view-INDEPENDENT DC
colour so no renderer and no view direction enters.
```

## `object_poses.py` — `_support_plane_placement()`

*Screen all candidates on a coarse slide, then FULLY refine the*

```text
Screen all candidates on a coarse slide, then FULLY refine the best few and decide on the
refined score.
Screen with the coarse score, but decide on the refined one: for a model that is already
near-vertical the candidates are nearly equivalent and the cheap proxy ranks them wrongly.
Drop rotations that face a side the reconstruction never observed, BEFORE scoring the
silhouette -- the silhouette is what cannot tell them apart. 35 deg sits between the
measured 13 deg (renders clean) and 74 deg (renders a smear).
Tunable because the right value depends on how widely the capture orbits the object: a
capture with a genuinely wide baseline can afford a tighter cut, and one as collinear as
the real capture here (2.7 deg median view angle) has almost no envelope to work with.
MOMASPLAT_OBS_MAX=999 disables the filter, which is how it was A/B'd against the controls.
```

## `object_poses.py` — `_support_plane_placement()`

*The as-reconstructed rotation is always refined, never screened out*

```text
The as-reconstructed rotation is always refined, never screened out. That is what makes
"the upright prior cannot make a placement worse" true rather than intended -- but it is
only half of it: the refinement must also be the SAME for every candidate, which it was
not until the scale sweep was equalised below. Both halves are needed.
Keep more candidates than the silhouette alone would justify. On a near-axisymmetric
object the silhouette genuinely cannot separate yaws -- measured, the WRONG face scored
0.776 against the right one's 0.591 -- so the screen's ranking is close to arbitrary among
them. What separates them is the observed-bearing filter above, applied BEFORE this screen;
carrying several candidates forward keeps the full refine from being decided by that noise.
(A colour tie-break against the recording was tried here and REVERTED: it also ranked
backwards, putting its minimum at a face 89 deg from any camera. See the note below.)
```

## `object_poses.py` — `_support_plane_placement()`

*Every candidate gets the same search, scale included*

```text
Every candidate gets the same search, scale included. The scale sweep used to be applied
only to the winner of the cheap screen, so a candidate's score depended on which other
candidates happened to be in the list: on real demo_59 the identity rotation scored 0.844
beside the upright candidates and 0.899 alone, so the pipeline shipped the worse rotation
because the better one was never given a sweep. A coarse scale grid here makes the
comparison fair; the winner still gets the fine sweep.
```

## `object_poses.py` — `_support_plane_placement()`

*NOT DONE: separating silhouette-equivalent rotations by COLOUR*

```text
NOT DONE: separating silhouette-equivalent rotations by COLOUR against the recording.
It is the obvious idea and it RANKS BACKWARDS. Calibrated on a known positive -- v2's
placement renders a crisp bottle, so the camera direction it yields in the model's frame
is the good face -- a fine yaw sweep on sim demo_8 put the colour minimum at yaw 290,
whose face is 89.4 deg from the good one (the worst available), while the best face
(yaw 80, 17.8 deg) scored nearly WORST on colour. Projecting sparse DC colours and
comparing inside the mask rewards whichever rotation happens to spray more mid-tone
pixels, not the one that looks right. `appearance()` above is left in place, unused, so
the next person can see what was tried; do not wire it in without re-running that sweep.
The real defect it was papering over is the 6.3 rotation: when that fit is weak, the
upright prior is free to spin the object about the vertical and the silhouette of a
near-axisymmetric object cannot object.
```

## `object_poses.py` — `build()`

*---- IS scene_up ACTUALLY UP?*

```text
---- IS `scene_up` ACTUALLY UP? Project it into this frame and ask the recorded mask. ----
Everything below inherits this vector: the upright prior stands the model along it, the
height solve measures along it, and the slide happens on the plane normal to it. A wrong
one produces exactly the symptoms that look like a bad reconstruction -- "long axis N deg
off the scene vertical", a slide that runs to its search boundary, a middling IoU -- and
it is otherwise SILENT. On runs/scratch_sim_v2 a vector 71.6 deg out held the placement at
IoU 0.392; correcting it gave 0.761 with no other change.
The object stands upright on a surface, so in a frame where it is visible the scene
vertical must project along the mask's own long axis. That is a non-circular check: it
compares the config against the RECORDING, not against another estimator. Two estimators
agreeing is what produced the bad value in the first place -- both read only camera
CENTRES, and a drive is nearly a straight line, so both shared the same blind spot.
```

## `object_poses.py` — `build()`

*Compare the LINE, not the direction*

```text
Compare the LINE, not the direction. `_support_plane_placement` resolves the sign
itself (it picks whichever sense moves the projected top UP the image), so a config
carrying a down-pointing vector is CORRECT and reads ~180 deg here. configs/real.yaml
does exactly that: 176.4 deg raw, at a known-good IoU of 0.850. Without this fold the
check calls the best-placed tree in the project wrong -- which is why a new gate gets
calibrated on a known POSITIVE and a known NEGATIVE before it is trusted.
```

## `object_poses.py` — `build()`

*---- THE CAMERA GENERATION WILL ACTUALLY RENDER FROM*

```text
---- THE CAMERA GENERATION WILL ACTUALLY RENDER FROM. ----
The gauge is deliberately a pre-grasp APPROACH frame (see above), while generation reads
`scene_poses`, which on a parked base is ONE registered pose of the MANIPULATION window
repeated over the episode. Those are two different cameras whenever the head or base
moves between the approach and the start of manipulation -- and the object trajectory is
stored RELATIVE to a camera, so composing it against the gauge while the renderer uses
the other displaces the object by the whole camera difference.
MEASURED on sim demo_8, whose head turns ~6 deg in the single frame at manipulation
start: the rendered object landed 130 px from the recorded mask (IoU 0.12) while the
placement itself was right (0.71 against the same mask from the renderer's camera).
This is the "derived under one transform, consumed under another" class of defect.
```

## `cli.py` — `_gen()`

*A DRY RUN MUST NOT WRITE*

```text
A DRY RUN MUST NOT WRITE. This used to call config.write() unconditionally, ~70 lines
above the --dry-run check, so `generate --dry-run` dropped a resolved config into the run
directory -- and because the path is derived from the run name, a dry run of a demo that
was ALREADY GENERATING overwrote the live run's config.yaml underneath it. Measured
2026-11-02: a dry run at 17:24 replaced a 16:24 run's config, reverting the two sampling
keys that run had been launched with.
```

## `cli.py` — `_gen()`

*Derive the camera offset from head_fk rather than the config's guesses*

```text
Derive the camera offset from head_fk rather than the config's guesses.
`_metric_novel_pose` rotates the camera about the base, reconstructing the base by
subtracting this offset, so an error here is zero at dyaw=0 and grows with the yaw.

The fallback keys are read with .get() and must stay optional: a derived value must
not depend on the existence of the guess it replaces.
```

## `cli.py` — `_bridge_cmd()`

*★ DERIVE THE OFFSET RATHER THAN ASKING FOR IT*

```text
★ DERIVE THE OFFSET RATHER THAN ASKING FOR IT. A wrong --offset is SILENT: it anchors on
  the wrong frame of the demo and the bridge comes out wrong with no error. The mapping
  was settled by image matching -- comparing shared_frames_merged/<global> against
  il_frames_padded/<demo>/rgb/<local> -- and for a manipulation demo it is
      block_start = global_start_end_frames[demo][2] - man_start_index
  which is what `scene-up` already uses. Three other derivations were tried and measured
  wrong, so this is the measured one and not a guess. --offset still overrides.
```

## `cli.py` — `_bridge_cmd()`

*---- CHECK: back-project the object into the robot's frame and see*

```text
---- CHECK: back-project the object into the robot's frame and see whether it lands in the
hand. Prefer the object-pose file the run will actually use: it encodes the placement
generation applies, so the check tests the real thing. The 6.3-aligned cloud is a
fallback, and on some captures its own placement is well off (see notes/troubleshooting-full.md), so a
check built on it can score a correct bridge as wrong.

Never a run's centroids.json: that is written by a previous generation run, so with
--variant it can hold a centroid from a different scene entirely. Print the source.
```

## `cli.py` — `_bridge_cmd()`

*Score where the object is actually held*

```text
Score where the object is actually held. At the start of manipulation
the gripper has not grasped yet, so report the closest approach over the
trajectory and name its frame rather than one arbitrary frame.

Score at T_WO @ model_centroid, not at T_WO[:3,3]. The translation is
where the model's coordinate origin lands, and that origin is an
arbitrary SfM gauge point tens of centimetres from the object itself, so
scoring it puts a long lever on every rotation error.
```

## `verify.py` — `_pose_gap()`

*The SIGNED VERTICAL offset to the nearest robot pixel, which the*

```text
The SIGNED VERTICAL offset to the nearest robot pixel, which the unsigned gap above
cannot express. Negative means the robot sits ABOVE the object -- the "gripper floats
over the cap" defect. Calibrated on four poses that were looked at, same run:
    origin   gap  6.7  vertical  +6.2     good
    -2.8 deg gap 54.3  vertical  +4.1     good
   +12.2 deg gap 34.1  vertical -33.4     BROKEN
   +15.1 deg gap 29.8  vertical -20.0     BROKEN
Note the gap RANKS THESE BACKWARDS -- the good -2.8 deg pose has the largest gap of
the four. The sign of the vertical offset separates them cleanly where the gap does
not, which is the same degeneracy that made this check pass broken poses before.
```

## `verify.py` — `run()`

*Judge the gap against the object's own size*

```text
Judge the gap against the object's own size. The equivalent radius sqrt(area/pi) is the
natural scale -- a gap of one radius means the gripper has left the object entirely --
and a fixed pixel cutoff cannot survive a change of resolution, object or camera
distance.
The gap is meaningless once the arm fills the frame: it has passed poses at 19-21 px,
better than a visibly good 47 px pose, in which the gripper was nowhere near the object.
When the robot covers a fifth of the frame instead of a twelfth, every point is near the
robot and the metric cannot fail -- the tell was that the two worst poses scored the
smallest gaps. The cut is 1.4x the origin's coverage, calibrated on poses that were
looked at: good 0.91/0.95/1.00x, broken 1.68/2.21/2.72x. Above it the honest answer is
that the check cannot judge the pose, not that the pose is fine.
```

## `reconstruct.py` — `_env()`

*The capture's own intrinsics must reach COLMAP*

```text
The capture's own intrinsics must reach COLMAP. `reconstruct_sparse.sh` falls back to a
hardcoded "1507.21, 1508.42, 960, 540" and the mapper runs with
--Mapper.ba_refine_focal_length 0, so a capture whose focal differs is reconstructed with
the wrong camera and can never correct it. One of our own trees came out 3.1% off this
way: the CLI wrote intrinsics.json and passed it to nobody. A wrong focal costs ~4 dB of
splat PSNR and bends the camera cloud out of plane, which breaks `scene-up` as well.
```

## `reconstruct.py` — `step_config()`

*run_object_gsplat.py splits its keys across three sections, and --*

```text
run_object_gsplat.py splits its keys across three sections, and -- unlike the scene
script -- it does NOT derive nav_demo itself. Missing nav_demo is a KeyError at the
Sim(3) step, after VGGT has already run.
These were two environments, split only because two different packages are both
called `pycolmap`. With the pure-python one vendored as `pycolmap_scene`, one env
serves both. See docs/install.md.
```

## `reconstruct.py` — `_ensure_object_sparse()`

*Name it the way the object stage does -- run_object_gsplat.py*

```text
Name it the way the object stage does -- run_object_gsplat.py builds
    filtered_obj_{object_index}{suffix}_all_{iou_threshold}
A glob plus cands[0] took the ALPHABETICALLY FIRST directory instead, so a tree with
more than one arm in it got the wrong one: with filtered_obj_0_all_0.5 beside
filtered_obj_0nocrop_all_0.5, '_' sorts before 'n' and the suffixed arm never got its
own `sparse`. Generation then fails in gsplat's loader with "no cameras file found",
which is the error this function exists to prevent.
```

## `progress.py` — `summarise()`

*★ MEASURE FROM THE BASE, NOT FROM THE FRAME ORIGIN*

```text
★ MEASURE FROM THE BASE, NOT FROM THE FRAME ORIGIN. This used to assume the base
  sits at the origin of its own odometry frame, which holds on the real capture
  (its anchor reads x -0.001, y 0.006) and NOT on sim, whose anchor is
  (0.689, 0.851) with a yaw of -33 deg. On sim the check was therefore measuring
  a distance from an arbitrary point and could not see an object placed out of
  reach. The sampler writes the anchor into base_delta_ik_perturbed.json.
```
