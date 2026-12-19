import shlex
from argparse import Namespace
from unittest.mock import patch

import pytest

from ros_docker_env import CONFIG_MAP, handle_build, handle_run, handle_run_nvidia
from ros_docker_env.cli import build_parser, main
from ros_docker_env.settings import CONTAINER_WORKSPACE


@pytest.mark.parametrize("gazebo", [False, True])
@pytest.mark.parametrize(
    "distro,config",
    CONFIG_MAP.items(),
)
def test_build_distribution(distro, config, gazebo, capsys):
    args = Namespace(
        rosdistro=distro,
        gazebo=gazebo,
        variant="desktop",
        extra_args=[],
    )

    handle_build(args)

    output = capsys.readouterr().out.strip()

    # Common assertions
    assert "docker build" in output
    assert f"--build-arg ROS_DISTRO={distro}" in output
    assert f"BASE_IMAGE={config['base']}" in output

    # Gazebo assertions
    if gazebo:
        assert f"--build-arg GZ_DISTRO={config['gz']}" in output


@pytest.mark.parametrize("nvidia", [False, True])
@pytest.mark.parametrize("gazebo", [False, True])
@pytest.mark.parametrize(
    "distro,config",
    CONFIG_MAP.items(),
)
def test_run_distribution(distro, config, gazebo, nvidia, capsys):
    image_tag = config["base"].split(":")[-1]

    image_name = f"ubuntu/ros_{distro}"
    if gazebo:
        image_name += "_gazebo"

    image_name = f"{image_name}:{image_tag}"

    args = Namespace(
        image_name=image_name,
        extra_args=[],
        container_command=[],
        keep=False,
        workspace=None,
    )

    with patch("ros_docker_env.runner.subprocess.run"):
        if nvidia:
            handle_run_nvidia(args)
        else:
            handle_run(args)

    output = capsys.readouterr().out.strip()

    # Common assertions
    assert "docker run" in output
    assert "--net=host" in output
    assert image_name in output

    # NVIDIA assertions
    if nvidia:
        assert "--gpus all" in output
        assert "NVIDIA_VISIBLE_DEVICES=all" in output
        assert "NVIDIA_DRIVER_CAPABILITIES=all" in output
    else:
        assert "--device /dev/dri" in output


# Parser-level tests: go through argparse like a real invocation.



@pytest.mark.parametrize(
    "argv",
    [
        ["build", "jazzy", "--gazebo"],
        ["build", "--gazebo", "jazzy"],
    ],
)
def test_parser_gazebo_flag_any_position(argv):
    args = build_parser().parse_args(argv)
    assert args.rosdistro == "jazzy"
    assert args.gazebo is True
    assert args.extra_args == []


def test_cli_build_gazebo(capsys):
    main(["build", "jazzy", "--gazebo", "--docker-arg=--no-cache"])
    output = capsys.readouterr().out

    assert "--build-arg GZ_DISTRO=gz-harmonic" in output
    assert "--build-arg DEV_BASE=gazebo" in output
    assert "--tag ubuntu/ros_jazzy_gazebo:noble" in output
    assert "--no-cache" in output
    # --gazebo is a rosdocker flag and must not leak to docker build
    assert "\n  --gazebo" not in output


def test_cli_build_without_gazebo_skips_gazebo_stage(capsys):
    main(["build", "humble"])
    output = capsys.readouterr().out

    assert "GZ_DISTRO" not in output
    assert "DEV_BASE" not in output


def test_cli_build_context_is_not_cwd(capsys):
    main(["build", "humble"])
    output = capsys.readouterr().out.strip()

    context = output.split()[-1]
    assert context != "."
    assert context.endswith("resources/docker")


def test_cli_run_passes_command_and_docker_args(capsys):
    with patch("ros_docker_env.runner.subprocess.run") as run:
        main(["run", "--docker-arg=--rm", "img:tag", "ros2", "topic", "list"])

    cmd = run.call_args.args[0]
    assert cmd[-4:] == ["img:tag", "ros2", "topic", "list"]
    assert "--rm" in cmd[: cmd.index("img:tag")]


@pytest.mark.parametrize("tty", [False, True])
def test_run_requests_tty_only_when_available(tty):
    with (
        patch("ros_docker_env.runner.sys.stdin.isatty", return_value=tty),
        patch("ros_docker_env.runner.sys.stdout.isatty", return_value=tty),
        patch("ros_docker_env.runner.subprocess.run") as run,
    ):
        main(["run", "img:tag"])

    cmd = run.call_args.args[0]
    assert "--interactive" in cmd
    assert ("--tty" in cmd) is tty


def _run_cmd(argv):
    with patch("ros_docker_env.runner.subprocess.run") as run:
        main(["run", *argv])
    return run.call_args.args[0]


def test_run_removes_container_by_default():
    assert "--rm" in _run_cmd(["img:tag"])


def test_run_keep_skips_rm():
    assert "--rm" not in _run_cmd(["--keep", "img:tag"])


def test_run_mounts_workspace(tmp_path):
    cmd = _run_cmd(["--workspace", str(tmp_path), "img:tag"])
    image_at = cmd.index("img:tag")
    assert f"{tmp_path}:{CONTAINER_WORKSPACE}" in cmd[:image_at]


def test_run_workspace_relative_path_is_made_absolute(tmp_path, monkeypatch):
    (tmp_path / "ws").mkdir()
    monkeypatch.chdir(tmp_path)
    cmd = _run_cmd(["-w", "ws", "img:tag"])
    assert f"{tmp_path / 'ws'}:{CONTAINER_WORKSPACE}" in cmd


def test_run_missing_workspace_exits(tmp_path, capsys):
    with (
        patch("ros_docker_env.runner.subprocess.run") as run,
        pytest.raises(SystemExit),
    ):
        main(["run", "-w", str(tmp_path / "nope"), "img:tag"])
    run.assert_not_called()
    assert "Workspace folder not found" in capsys.readouterr().err


def test_cli_build_ros_base_variant(capsys):
    main(["build", "humble", "--variant", "ros-base"])
    output = capsys.readouterr().out

    assert "--build-arg ROS_VARIANT=ros-base" in output
    assert "--tag ubuntu/ros_humble_base:jammy" in output


def test_cli_build_does_not_force_tty_progress(capsys):
    main(["build", "humble"])
    assert "--progress" not in capsys.readouterr().out


def test_cli_build_output_is_valid_shell(capsys):
    """Each line holds one option; extra args with spaces stay quoted."""
    main(["build", "humble", "--docker-arg=--label=note=a --b"])
    output = capsys.readouterr().out.strip()

    tokens = shlex.split(output)
    assert tokens[:2] == ["docker", "build"]
    assert "--label=note=a --b" in tokens
    assert all(line.endswith(" \\") for line in output.splitlines()[:-1])
