#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/scripts/ros_env.sh"

cd "$ROBOT_XJ_HOME"
exec ros2 run robot_navigation g1_navigate_to_pose "$@"
