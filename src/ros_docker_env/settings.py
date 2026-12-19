"""
ros-docker-env
"""
from importlib import resources

resources_path = resources.files("ros_docker_env.resources")

# Workspace folder inside the image (created by base.Dockerfile).
CONTAINER_WORKSPACE = "/home/ros2user/ros2_ws"

# Mapping configuration
# good to know: https://gazebosim.org/docs/latest/ros_installation/
CONFIG_MAP = {
    "humble": {
        "base": "ubuntu:jammy",
        "gz": "ignition-fortress"
    },
    "jazzy": {
        "base": "ubuntu:noble",
        "gz": "gz-harmonic"
    },
    "kilted": {
        "base": "ubuntu:noble",
        "gz": "gz-ionic"
    },
    "lyrical": {
        "base": "ubuntu:resolute",
        "gz": "gz-jetty"
    }
}


RUN_EPILOG = """
examples:
  Run an image:
    rosdocker run ros:jazzy

  Run with NVIDIA support:
    rosdocker run --nvidia ubuntu/ros_lyrical_gazebo:resolute

  Execute a command inside the container:
    rosdocker run ubuntu/ros_lyrical_gazebo:resolute ros2 topic list

  Mount the current folder as the ROS workspace:
    rosdocker run --workspace . ubuntu/ros_jazzy:noble

  Keep the container after it exits:
    rosdocker run --keep ubuntu/ros_jazzy:noble

  Execute a shell command:
    rosdocker run ubuntu/ros_lyrical_gazebo:resolute bash -c "echo hello"

  Pass extra arguments to docker run:
    rosdocker run --docker-arg=--privileged ubuntu/ros_lyrical_gazebo:resolute

  Pass multiple Docker arguments:
    rosdocker run \\
      --docker-arg=--privileged \\
      --docker-arg=--name=ros \\
      ubuntu/ros_lyrical_gazebo:resolute

  Pass Docker arguments and execute a command:
    rosdocker run \\
      --docker-arg="--volume=/dev:/dev" \\
      ubuntu/ros_lyrical_gazebo:resolute \\
      ros2 topic list
"""
