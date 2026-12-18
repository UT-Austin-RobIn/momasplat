# Troubleshooting

## torch loses CUDA after installing the simulator

If `torch.cuda.is_available()` comes back `False` once BEHAVIOR-1K's `setup.sh` has run, it
replaced your torch with a build that cannot drive your GPU. This happens every time if the pin
is not already in place. Repair it:

```bash
python install.py --fix-torch
```

Then check again — you want `2.6.0+cu124 True`. Installing the pin *before* `setup.sh` avoids it
entirely, which is why [step 2](install.md#2-install-the-simulator) does it in that order.

## `setup.sh` says torch 2.6.0 does not exist, offering only 2.4.0 and 2.4.1

You used `--new-env`. That flag builds an environment without `pip`, so every `pip install` in
the script quietly targets your system Python, and 2.4.x is the newest build available there.
The versions pip offers you name the interpreter it is installing into.

```bash
conda env remove -n behavior
```

Then follow [step 2](install.md#2-install-the-simulator), which creates the environment with
`pip` on the line.

## `returned non-zero exit status 139` and no demonstrations were written

A generation lane needs about 20 GB on its card and another process took it. The exit code comes
from the parent reporting the child's death, so it names nothing useful; `momasplat` reads the
inverse-kinematics log and tells you which GPU filled up. Pick a free one:

```bash
nvidia-smi --query-gpu=index,memory.used,memory.total --format=csv
momasplat generate --domain <domain> --variant <name> --demo <demo> --gpu <free card>
```

## Still stuck?

Every other failure this pipeline is known to produce is in
[`notes/troubleshooting-full.md`](https://github.com/UT-Austin-RobIn/momasplat/blob/main/notes/troubleshooting-full.md),
titled by the error message so you can search it. If you are working with a coding agent, hand it
that file.

Otherwise open an issue on the [repository](https://github.com/UT-Austin-RobIn/momasplat/issues)
with your OS, GPU, driver version, and the exact command plus traceback.
