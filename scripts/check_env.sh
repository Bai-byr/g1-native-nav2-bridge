#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROS_DISTRO="${ROS_DISTRO:-humble}"

ok() { printf "[OK] %s\n" "$1"; }
warn() { printf "[WARN] %s\n" "$1"; }
miss() { printf "[MISS] %s\n" "$1"; FAILED=1; }

FAILED=0
IS_UBUNTU_2204=0

echo "Project: $ROOT_DIR"
echo "Expected OS: Ubuntu 22.04 + ROS 2 Humble"
echo

if [[ -r /etc/os-release ]]; then
  # shellcheck disable=SC1091
  source /etc/os-release
  if [[ "${ID:-}" == "ubuntu" && "${VERSION_ID:-}" == "22.04" ]]; then
    IS_UBUNTU_2204=1
    ok "Ubuntu 22.04 detected"
  else
    warn "Current OS is ${PRETTY_NAME:-unknown}; ROS 2 Humble is recommended on Ubuntu 22.04"
  fi
else
  warn "No /etc/os-release found; this is probably not a native Ubuntu ROS machine"
fi

if [[ -f "/opt/ros/$ROS_DISTRO/setup.bash" ]]; then
  ok "ROS setup found: /opt/ros/$ROS_DISTRO/setup.bash"
  # shellcheck disable=SC1090
  source "/opt/ros/$ROS_DISTRO/setup.bash"
else
  miss "ROS setup missing: /opt/ros/$ROS_DISTRO/setup.bash"
fi

for cmd in ros2 colcon cmake make g++ python3; do
  if command -v "$cmd" >/dev/null 2>&1; then
    ok "$cmd: $(command -v "$cmd")"
  else
    miss "$cmd not found"
  fi
done

G1_APP_ROOT="${G1_APP_ROOT:-/home/agi/app}"
if [[ -d "$G1_APP_ROOT" ]]; then
  ok "G1 vendor runtime: $G1_APP_ROOT"
else
  miss "G1 vendor runtime missing: $G1_APP_ROOT"
fi

if command -v rosdep >/dev/null 2>&1; then
  ok "rosdep: $(command -v rosdep)"
else
  miss "rosdep not found"
fi

if [[ -f "$ROOT_DIR/robot_data/maps/map.yaml" ]]; then
  ok "Nav2 map metadata found"
else
  warn "robot_data/maps/map.yaml missing; export a G1 native map first"
fi

echo
if [[ "$FAILED" -ne 0 ]]; then
  if [[ "$IS_UBUNTU_2204" -eq 1 ]]; then
    echo "Environment is incomplete. In VS Code run task: ROS: Install Ubuntu Humble deps"
  else
    echo "Environment is incomplete. Use an Ubuntu 22.04 ROS host or reopen this folder in the VS Code dev container."
  fi
  exit 1
fi

echo "Environment looks ready."
