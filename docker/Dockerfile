# Copyright 2026 Universitat Jaume I - IRSLab / CIRTESU
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

# SURA runtime for ROS 2 Jazzy (Ubuntu 24.04), for amd64 and arm64.
# `sura start` builds it the first time. By hand: docker build -t sura:jazzy docker
FROM ros:jazzy-ros-base

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    cmake \
    curl \
    git \
    i2c-tools \
    iputils-ping \
    libboost-coroutine-dev \
    libeigen3-dev \
    libgpiod2t64 \
    libncurses-dev \
    libopencv-dev \
    liborocos-kdl-dev \
    libtinyxml2-dev \
    libyaml-cpp-dev \
    libzmq3-dev \
    nano \
    nlohmann-json3-dev \
    python3-colcon-common-extensions \
    python3-dev \
    python3-pip \
    python3-rpi-lgpio \
    python3-serial \
    python3-smbus2 \
    python3-vcstool \
    python3-yaml \
    socat \
    unzip \
    wget \
    zip \
    ros-jazzy-aruco-opencv \
    ros-jazzy-behaviortree-cpp-v3 \
    ros-jazzy-camera-info-manager \
    ros-jazzy-compressed-image-transport \
    ros-jazzy-cv-bridge \
    ros-jazzy-diagnostic-aggregator \
    ros-jazzy-image-proc \
    ros-jazzy-image-transport \
    ros-jazzy-imu-filter-madgwick \
    ros-jazzy-interactive-markers \
    ros-jazzy-joy \
    ros-jazzy-kdl-parser \
    ros-jazzy-osqp-vendor \
    ros-jazzy-rmw-cyclonedds-cpp \
    ros-jazzy-robot-localization \
    ros-jazzy-ros2-control \
    ros-jazzy-ros2-controllers \
    ros-jazzy-tf2-geometry-msgs \
    ros-jazzy-topic-tools \
    ros-jazzy-usb-cam \
    ros-jazzy-xacro \
  && rm -rf /var/lib/apt/lists/*

# Python access to the Navigator board, for the diagnostic tools. Ubuntu 24.04 asks for the flag
# before installing with pip outside a virtual environment.
RUN pip3 install --no-cache-dir --break-system-packages bluerobotics-navigator adafruit-blinka

ENV RMW_IMPLEMENTATION=rmw_cyclonedds_cpp

RUN echo "source /opt/ros/jazzy/setup.bash" >> /root/.bashrc
