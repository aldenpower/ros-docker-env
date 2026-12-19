ARG BASE_IMAGE=ubuntu:jammy
# Stage the dev image builds on: "ros", or "gazebo" to include Gazebo.
ARG DEV_BASE=ros

# System packages are installed as root; the image switches to the
# non-root user only in the final dev stage. sudo stays installed for
# interactive use inside the container.

# Stage 1
FROM ${BASE_IMAGE} AS base

# Fail a RUN if any command in a pipe fails (e.g. curl | gpg).
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

ARG USER_UID
ENV USERNAME=ros2user
ENV LANG=C.UTF-8
ENV LC_ALL=C.UTF-8

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y \
        sudo \
        curl \
        gnupg2 \
        lsb-release \
        ca-certificates \
        tzdata \
        bash-completion \
        build-essential \
        cmake \
        wget \
        python3-pip \
        software-properties-common \
    && rm -rf /var/lib/apt/lists/*

RUN if getent passwd "${USER_UID}" > /dev/null; then \
        existing_user="$(getent passwd "${USER_UID}" | cut -d: -f1)"; \
        usermod \
            --login "${USERNAME}" \
            --home "/home/${USERNAME}" \
            --move-home \
            "${existing_user}"; \
    else \
        useradd \
            --uid "${USER_UID}" \
            --create-home \
            --shell /bin/bash \
            "${USERNAME}"; \
    fi \
    && usermod -aG sudo "${USERNAME}" \
    && echo "${USERNAME} ALL=(ALL) NOPASSWD:ALL" \
        > "/etc/sudoers.d/${USERNAME}"


# Stage 2
FROM base AS ros
ARG ROS_DISTRO
# ROS metapackage: "desktop" (GUI tools such as rviz) or "ros-base".
ARG ROS_VARIANT=desktop
ENV ROS_DISTRO=${ROS_DISTRO}

RUN curl -fsSL \
        https://raw.githubusercontent.com/ros/rosdistro/master/ros.asc \
    | gpg --dearmor \
        -o /usr/share/keyrings/ros-archive-keyring.gpg \
    && echo \
        "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://packages.ros.org/ros2/ubuntu $(lsb_release -cs) main" \
        > /etc/apt/sources.list.d/ros2.list \
    && apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y \
        ros-dev-tools \
        "ros-${ROS_DISTRO}-${ROS_VARIANT}" \
        python3-rosdep \
    && rosdep init \
    && rm -rf /var/lib/apt/lists/*


# Stage 3
FROM ros AS gazebo
ARG GZ_DISTRO
ENV GZ_DISTRO=${GZ_DISTRO}

RUN curl -fsSL \
        https://packages.osrfoundation.org/gazebo.gpg \
        -o /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg \
    && echo \
        "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] https://packages.osrfoundation.org/gazebo/ubuntu-stable $(lsb_release -cs) main" \
        > /etc/apt/sources.list.d/gazebo-stable.list \
    && apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y \
        "${GZ_DISTRO}" \
    && rm -rf /var/lib/apt/lists/*


# Stage 4
FROM ${DEV_BASE} AS dev

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y \
        vim \
        tmux \
    && rm -rf /var/lib/apt/lists/*

COPY --from=scripts . /usr/local/bin/
COPY --from=docker entrypoint.py /usr/local/bin/entrypoint.py

USER ${USERNAME}
WORKDIR /home/${USERNAME}

COPY --chown=${USERNAME} --from=tmux tmux.conf /home/${USERNAME}/.tmux.conf
COPY --chown=${USERNAME} --from=bash bash_aliases /home/${USERNAME}/.bash_aliases
COPY --chown=${USERNAME} --from=bash bash_prompt /home/${USERNAME}/.bash_prompt

# rosdep's cache lives in the user's home, so update it as the user.
RUN rosdep update \
    && mkdir -p "${HOME}/ros2_ws" \
    && printf '\n[ -f "$HOME/.bash_prompt" ] && . "$HOME/.bash_prompt"\n' \
        >> "${HOME}/.bashrc" \
    && printf '\nsource /opt/ros/%s/setup.bash\n' "${ROS_DISTRO}" \
        >> "${HOME}/.bashrc" \
    && printf '[ -f "$HOME/ros2_ws/install/setup.bash" ] && . "$HOME/ros2_ws/install/setup.bash"\n' \
        >> "${HOME}/.bashrc"

ENTRYPOINT ["python3", "/usr/local/bin/entrypoint.py"]

CMD ["bash"]
