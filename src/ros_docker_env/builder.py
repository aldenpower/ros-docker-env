"""
ROS Docker Environment Builder

Generates the ``docker build`` command for a ROS 2 development image.

Features:
    - Ubuntu base image selected from the ROS distribution (CONFIG_MAP)
    - ROS variant: desktop (default) or ros-base
    - Optional Gazebo installation
    - Image user matches the host user's UID

Main entrypoint:
    - handle_build(args)
"""

import shlex
from os import getuid

from .settings import CONFIG_MAP, resources_path


def image_name_for(distro: str, variant: str, gazebo: bool) -> str:
    """Return the image tag rosdocker build uses for these options."""
    name = f"ubuntu/ros_{distro}"
    if variant != "desktop":
        name += "_base"
    if gazebo:
        name += "_gazebo"
    tag = CONFIG_MAP[distro]["base"].split(":")[-1]
    return f"{name}:{tag}"


def handle_build(args) -> str:
    """
    Print (and return) a Docker build command for a ROS dev image.

    Args:
        args:
            Parsed argparse namespace containing:
                - rosdistro (str): ROS distribution name (CONFIG_MAP key).
                - variant (str): "desktop" or "ros-base".
                - gazebo (bool): Install Gazebo.
                - extra_args (list[str]): Extra docker build arguments.
    """
    distro = args.rosdistro
    config = CONFIG_MAP[distro]

    def resource(name: str) -> str:
        return str(resources_path.joinpath(name))

    # One entry per output line: an option and its value stay together.
    lines = [
        ["docker", "build"],
        ["--target", "dev"],
        ["--build-arg", f"USER_UID={getuid()}"],
        ["--build-arg", f"BASE_IMAGE={config['base']}"],
        ["--build-arg", f"ROS_DISTRO={distro}"],
        ["--build-arg", f"ROS_VARIANT={args.variant}"],
    ]
    if args.gazebo:
        lines += [
            ["--build-arg", f"GZ_DISTRO={config['gz']}"],
            ["--build-arg", "DEV_BASE=gazebo"],
        ]
    lines += [
        ["--build-context", f"{name}={resource(name)}"]
        for name in ("tmux", "bash", "docker", "scripts")
    ]
    lines += [
        ["--tag", image_name_for(distro, args.variant, args.gazebo)],
        *([arg] for arg in args.extra_args),
        ["--file", resource("docker/base.Dockerfile")],
        # The Dockerfile only copies from named build contexts, so use the
        # small resources folder as the main context rather than the cwd.
        [resource("docker")],
    ]

    command = " \\\n  ".join(shlex.join(line) for line in lines)
    print(command)
    return command
