#!/usr/bin/env bash
set -euo pipefail

YES=0
if [[ "${1:-}" == "--yes" || "${1:-}" == "-y" ]]; then
  YES=1
fi

if [[ ! -r /etc/os-release ]]; then
  echo "This installer is for Ubuntu 22.04 with ROS 2 Humble."
  exit 1
fi

# shellcheck disable=SC1091
source /etc/os-release
if [[ "${ID:-}" != "ubuntu" || "${VERSION_ID:-}" != "22.04" ]]; then
  echo "Expected Ubuntu 22.04, got ${PRETTY_NAME:-unknown}."
  echo "Use the VS Code dev container or deploy on the robot/Ubuntu host."
  exit 1
fi

APT_YES=()
if [[ "$YES" -eq 1 ]]; then
  APT_YES=(-y)
fi

sudo apt-get update
sudo apt-get install "${APT_YES[@]}" \
  build-essential \
  cmake \
  git \
  python3-colcon-common-extensions \
  python3-rosdep \
  software-properties-common

sudo apt-get install "${APT_YES[@]}" \
  ros-humble-common-interfaces \
  ros-humble-nav2-bringup \
  ros-humble-robot-state-publisher \
  ros-humble-rviz2 \
  ros-humble-tf2-geometry-msgs

if ! rosdep db >/dev/null 2>&1; then
  sudo rosdep init 2>/dev/null || true
fi
rosdep update

echo
echo "System dependencies installed."
echo "Still required: the G1 vendor runtime/GDK, normally at /home/agi/app."
echo "See docs/G1_NATIVE_MAPPING_AND_NAV2.md before building or running."
