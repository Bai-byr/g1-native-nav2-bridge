#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROS_DISTRO="${ROS_DISTRO:-humble}"

if [[ -f "/opt/ros/$ROS_DISTRO/setup.bash" ]]; then
  # shellcheck disable=SC1090
  set +u
  source "/opt/ros/$ROS_DISTRO/setup.bash"
  set -u
fi

if [[ -f "$ROOT_DIR/install/setup.bash" ]]; then
  # shellcheck disable=SC1091
  set +u
  source "$ROOT_DIR/install/setup.bash"
  set -u
fi

echo "ROS_DISTRO=${ROS_DISTRO}"
echo "ROBOT_XJ_HOME=${ROBOT_XJ_HOME:-$ROOT_DIR}"
echo
ros2 pkg list | grep -E '^(robot_navigation|nav2_bringup|robot_state_publisher)$' || true
echo
find "$ROOT_DIR/robot_data/maps" -maxdepth 1 -type f \( -name '*.yaml' -o -name '*.pgm' \) -print | sort
