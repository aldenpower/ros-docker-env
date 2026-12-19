"""Docker container runner."""

import os
import shlex
import subprocess
import sys

from .settings import CONTAINER_WORKSPACE
from .utils import eprint


def get_base_run_args():
    """Return common arguments for Docker runs."""
    args = ["docker", "run", "--interactive"]
    # Only ask for a TTY when there is one; otherwise docker fails with
    # "the input device is not a TTY" (CI, scripts, piped input).
    if sys.stdin.isatty() and sys.stdout.isatty():
        args.append("--tty")
    return args + [
        "--net=host",
        "--ipc=host",
        "--env",
        f"DISPLAY={os.environ.get('DISPLAY', '')}",
        "--volume",
        "/tmp/.X11-unix:/tmp/.X11-unix:rw",
        "--user",
        f"{os.getuid()}:{os.getgid()}",
    ]


def build_run_command(args, nvidia=False):
    """Build the Docker run command."""
    run_cmd = get_base_run_args()

    if nvidia:
        run_cmd.extend([
            "--gpus",
            "all",
            "--env",
            "NVIDIA_VISIBLE_DEVICES=all",
            "--env",
            "NVIDIA_DRIVER_CAPABILITIES=all",
            "--device",
            "/dev/dri:/dev/dri",
            "--shm-size=1g",
        ])
    else:
        run_cmd.extend([
            "--device",
            "/dev/dri",
        ])

    if not args.keep:
        run_cmd.append("--rm")

    if args.workspace:
        workspace = os.path.abspath(args.workspace)
        run_cmd.extend(["--volume", f"{workspace}:{CONTAINER_WORKSPACE}"])

    run_cmd.extend(args.extra_args)

    run_cmd.append(args.image_name)

    run_cmd.extend(args.container_command)

    return run_cmd


def run_container(args, nvidia=False):
    """Run the Docker container."""
    if args.workspace and not os.path.isdir(args.workspace):
        eprint(f"Workspace folder not found: {args.workspace}")
        sys.exit(1)

    run_cmd = build_run_command(args, nvidia=nvidia)

    mode = "NVIDIA" if nvidia else "Standard"
    print(f"Running ({mode}): {shlex.join(run_cmd)}")

    try:
        subprocess.run(run_cmd, check=True)
    except subprocess.CalledProcessError as e:
        eprint(f"Docker run failed with exit code {e.returncode}")
        sys.exit(e.returncode)


def handle_run(args):
    """Run a standard Docker container."""
    run_container(args)


def handle_run_nvidia(args):
    """Run a Docker container with NVIDIA support."""
    run_container(args, nvidia=True)
