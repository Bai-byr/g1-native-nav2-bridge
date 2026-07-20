#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROS_DISTRO="${ROS_DISTRO:-humble}"

if [[ -f "/opt/ros/$ROS_DISTRO/setup.bash" ]]; then
  # shellcheck disable=SC1090
  source "/opt/ros/$ROS_DISTRO/setup.bash"
else
  echo "Missing /opt/ros/$ROS_DISTRO/setup.bash"
  exit 1
fi

cd "$ROOT_DIR"
export ROBOT_XJ_HOME="$ROOT_DIR"

# genie_msgs and a2d_sdk are supplied by the G1 vendor runtime, rather than
# by rosdep. See README.md before building or running on a real robot.
rosdep install --from-paths src --ignore-src -r -y --rosdistro "$ROS_DISTRO" \
  --skip-keys genie_msgs
colcon build --symlink-install --cmake-args -DCMAKE_BUILD_TYPE=Release
