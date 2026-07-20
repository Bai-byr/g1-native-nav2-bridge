#!/usr/bin/env bash

# Source this file before running project commands:
#   source scripts/ros_env.sh

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  echo "Use: source scripts/ros_env.sh"
  exit 1
fi

# ROS/colcon setup files access optional variables without ${var:-} guards.
# Wrapper scripts in this project use `set -u`, so suspend nounset while
# sourcing the environment and restore the caller's setting at the end.
ROBOT_XJ_RESTORE_NOUNSET=0
case "$-" in
  *u*)
    ROBOT_XJ_RESTORE_NOUNSET=1
    set +u
    ;;
esac

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export ROBOT_XJ_HOME="${ROBOT_XJ_HOME:-$(cd "$SCRIPT_DIR/.." && pwd)}"
export ROS_DISTRO="${ROS_DISTRO:-humble}"

ROS_SETUP="/opt/ros/$ROS_DISTRO/setup.bash"
if [[ -f "$ROS_SETUP" ]]; then
  # shellcheck disable=SC1090
  source "$ROS_SETUP"
else
  echo "WARN: $ROS_SETUP not found. Install ROS 2 $ROS_DISTRO or open the dev container."
fi

# The G1 vendor runtime is not a regular colcon prefix, so expose its
# Python packages and shared libraries explicitly.
G1_APP_ROOT="${G1_APP_ROOT:-/home/agi/app}"
if [[ -d "$G1_APP_ROOT" ]]; then
  # Keep the standard Humble runtime first. The vendor prefix also contains
  # rclpy and ROS CLI copies which cannot reliably exchange DDS data with the
  # system ROS installation when they take precedence.
  export PYTHONPATH="${PYTHONPATH:-}:$G1_APP_ROOT/local/lib/python3.10/dist-packages"
  export LD_LIBRARY_PATH="${LD_LIBRARY_PATH:-}:$G1_APP_ROOT/lib:$G1_APP_ROOT/local/lib"
  export PATH="${PATH}:$G1_APP_ROOT/bin"

  export LOCATOR_IP="${LOCATOR_IP:-10.42.0.101}"
  export AORTA_DISCOVERY_URI="${AORTA_DISCOVERY_URI:-http://10.42.0.101:2379}"
fi

WORKSPACE_SETUP="$ROBOT_XJ_HOME/install/setup.bash"
if [[ -f "$WORKSPACE_SETUP" ]]; then
  # shellcheck disable=SC1090
  source "$WORKSPACE_SETUP"
else
  echo "WARN: $WORKSPACE_SETUP not found. Run: colcon build --symlink-install"
fi

export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-0}"
export RMW_IMPLEMENTATION="${RMW_IMPLEMENTATION:-rmw_fastrtps_cpp}"
# The stock G1 HAL processes run with localhost-only DDS. Do not inherit a
# login-shell default of 0, otherwise their endpoints are visible only
# intermittently and requests/data do not flow.
export ROS_LOCALHOST_ONLY="${G1_ROS_LOCALHOST_ONLY:-1}"

if [[ "$ROBOT_XJ_RESTORE_NOUNSET" -eq 1 ]]; then
  set -u
fi
unset ROBOT_XJ_RESTORE_NOUNSET
