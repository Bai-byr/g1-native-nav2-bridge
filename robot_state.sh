#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/scripts/ros_env.sh"

cd "$ROBOT_XJ_HOME"
ros2 launch robot_navigation robot_state_publisher.launch.py
