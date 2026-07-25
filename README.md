# G1 Native Nav2 Bridge

[English](README.md) | [中文](README.zh-CN.md)

> [!IMPORTANT]
> You are viewing the **coordinate-navigation branch**. It adds an annotated
> map-coordinate reference, static goal validation, and command-line
> `NavigateToPose` operation without requiring RViz. Read the
> [full coordinate-navigation README](README.coordinate-navigation.md) or the
> [Chinese version](README.coordinate-navigation.zh-CN.md).

## Demo: native G1 navigation vs migrated Nav2

| G1 native navigation | Migrated ROS 2 Nav2 |
| :---: | :---: |
| ![G1 native navigation](docs/assets/g1_native_navigation_demo.png) | ![Migrated G1 Nav2 navigation in RViz](docs/assets/g1_nav2_rviz_demo.png) |

The left image shows the original G1 navigation interface and route. The right
image was captured during a physical `NavigateToPose` run of this migration:
the map, TF, front lidar, global planner, controller, costmaps, and Navigation
2 feedback were active. The run later completed with `Goal succeeded`.

An experimental ROS 2 bridge that connects the G1's **native map and native localization** to Nav2. It is intended for developers who want to set goals in RViz, inspect costmaps, or study Nav2 planning and control while leaving mapping, map management, and relocalization to the G1 vendor system.

> [!WARNING]
> This project sends velocity commands to a physical robot. Test only with a working emergency stop, a cleared operating area, and a safety observer. Make the first goal a short, unobstructed 0.5–1.0 m movement. This is not production-ready and has not been validated on every G1 firmware version.

## Scope

G1 has three mutually exclusive operating routes. A single motion task must use only one route; two systems must never control the base or publish the same localization TF at once.

| Route | Entry point | Best for |
| --- | --- | --- |
| G1 native Web/HMI | Browser HMI | Routine mapping, map management, and vendor-navigation checks |
| G1 native ROS 2/GDK | `/hal/...` services or vendor SDK | Automated mapping, relocalization, and vendor navigation |
| This Nav2 migration | ROS 2, Nav2, and RViz | RViz goals, costmaps, planning, and obstacle-avoidance research |

This repository implements only the third route; it does not replace SLAM:

```text
G1 native Web HMI / GDK mapping
              │
              ▼
          G1 .smap map
              │  generate_g1_smap_nav2_map.py
              ▼
      Nav2 map.pgm + map.yaml

G1 native localization ───────► /odom and odom → base_link
G1 front lidar (UDP) ─────────► /scan
Nav2 /cmd_vel ────────────────► G1 base velocity interface
```

The repository provides an `.smap`-to-Nav2 map converter, G1 pose/lidar/velocity bridge nodes, and Nav2 launch configuration. It does not provide the G1 vendor GDK, firmware, site maps, calibration data, or the lidar-forwarding program. It does not use Livox, FAST-LIO, PCD mapping, or AMCL as its localization source.

For the full three-route operating manual, see the [Chinese G1 Web / ROS 2 / Nav2 guide](docs/G1_原生Web_ROS2_Nav2操作指南.md).

## Safety and exclusivity rules

- Do not call native ROS 2 `mapping_control` or start Nav2 while G1 Web mapping is active.
- Do not run `navigation.sh` while native Web/HMI or native ROS 2 navigation is active.
- While Nav2 is running, send goals only through **Nav2 Goal** in RViz; do not send native goals through Web/HMI or `/hal/nav/...`.
- Do not run another localization system that publishes `map → odom`; this project uses G1 native localization with a fixed map alignment.
- The front lidar covers about 270°, leaving a rear blind spot. Avoid autonomous reversing unless rear sensing is added.

## Requirements

- A G1 with native `robot-service`, map management, and relocalization working;
- A G1 runtime/GDK matching the installed firmware (commonly `/home/agi/app`);
- Ubuntu 22.04 and ROS 2 Humble;
- Safe physical access to the robot and a working emergency stop.

`genie_msgs` and `a2d_sdk` are supplied by the vendor runtime; they cannot be installed by this repository or `rosdep`. Do not copy GDK binaries from an unknown source.

## Install and build

Run the following on the G1 Ubuntu host, or on an Ubuntu 22.04 host with a compatible GDK:

```bash
git clone https://github.com/Bai-byr/g1-native-nav2-bridge.git
cd g1-native-nav2-bridge

# First-time dependency installation; this requests sudo privileges.
./env_install.sh --yes

# Build the workspace.
./scripts/build.sh

# Load ROS, the G1 runtime, and this workspace; then inspect the result.
source scripts/ros_env.sh
./scripts/doctor.sh
```

If the G1 runtime is not in the default location, set it in every ROS 2 terminal:

```bash
export G1_APP_ROOT=/path/to/g1/app
source scripts/ros_env.sh
```

`doctor.sh` should list `robot_navigation`, `nav2_bringup`, and `robot_state_publisher`. If `robot_navigation` is missing, rerun `./scripts/build.sh` and source `scripts/ros_env.sh` again.

## Create a Nav2 map from a G1 native map

1. Use G1 Web HMI or the vendor GDK in manual mode to create and save a map. Drive slowly, make small loops before expanding coverage, and confirm native relocalization works when finished.
2. Export the `.smap` file to a local temporary path, for example `robot_data/g1_vendor_map/f1.smap`. This directory is ignored by Git; **do not commit site maps**.
3. Convert it to a Nav2 occupancy map:

```bash
python3 scripts/generate_g1_smap_nav2_map.py \
  --smap robot_data/g1_vendor_map/f1.smap \
  --pgm robot_data/maps/map.pgm \
  --min-component-cells 6
```

4. Use the command output to update `robot_data/maps/map.yaml`:

```yaml
image: map.pgm
resolution: <resolution printed by the converter>
origin: [<min_x printed by the converter>, <min_y printed by the converter>, 0.0]
```

The converter produces only `map.pgm`; `map.yaml` must use the matching resolution and origin. It removes isolated point clusters smaller than six cells to avoid over-filtering walls and fixed obstacles.

## Run the Nav2 migration

### 1. Pre-flight check

Before starting Nav2, verify that:

1. G1 has relocalized on the native map corresponding to the `.smap`, with a correct pose and confidence;
2. no native Web/HMI or native ROS 2 navigation task is active;
3. the previous Nav2 process has stopped and the area around the robot is clear;
4. a front-lidar forwarder is running and sends data to this project's UDP port `45557`.

[`deploy/g1-front-laser-forwarder.service`](deploy/g1-front-laser-forwarder.service) is an **example** systemd unit for an already deployed forwarder. Its `ExecStart`, target IP, and working directory must be adapted to the target robot. The forwarding program itself is not included in this repository.

### 2. Start Nav2

```bash
source scripts/ros_env.sh
./navigation.sh
```

Startup will:

1. switch G1 to external-control `MANUAL` mode (`mode=1`);
2. bridge native pose to `/odom` and `odom → base_link`;
3. receive front-lidar UDP packets and publish `/scan`;
4. publish a static `map → odom` transform and start Nav2;
5. forward Nav2 `/cmd_vel` to the G1 base (default linear and angular limits: `0.20`).

In another terminal, validate sensor and odometry data:

```bash
cd g1-native-nav2-bridge
source scripts/ros_env.sh
ros2 topic echo /scan --once
ros2 topic echo /odom --once
```

### 3. Send a goal in RViz

```bash
source scripts/ros_env.sh
rviz2 -d robot_xj_project.rviz
```

Set the fixed frame to `map`. After the map, robot model, TF, and `LaserScan` align, use **Nav2 Goal** to send a short goal in front of the robot. Do not use `2D Pose Estimate` to overwrite native G1 localization.

### 4. Stop and restore native control

1. Press `Ctrl-C` in the `navigation.sh` terminal, close RViz, and verify the robot has stopped.
2. Stop the lidar-forwarder service if it was started through systemd.
3. Reload the environment and switch G1 back to native `AUTO` mode (`mode=2`):

```bash
source scripts/ros_env.sh
ros2 service call /hal/switch_nav_mode \
  genie_msgs/srv/AGVModeControl \
  "{header: {stamp: {sec: 0, nanosec: 0}, frame_id: ''}, mode: 2}"
```

If the native interface still cannot control the base, do not repeatedly restart Nav2. Verify that the robot is stationary; if needed, restart G1 and first verify native manual control.

## Troubleshooting

| Symptom | Check first |
| --- | --- |
| `genie_msgs` or `a2d_sdk` is missing | Confirm a firmware-matched G1 GDK, set `G1_APP_ROOT`, and source `scripts/ros_env.sh` again. |
| No `/scan` data | Check the internal lidar forwarder, UDP port `45557`, target IP, and robot network. |
| Nav2 cannot load the map | Confirm `map.pgm` exists and that `map.yaml` matches the `.smap` resolution and origin. |
| Map, robot, or lidar are misaligned | Stop Nav2, relocalize in the G1 native system, and check `map_to_odom_x`, `map_to_odom_y`, and `map_to_odom_yaw`. |
| G1 native UI cannot control the base | Nav2 may have left the robot in `MANUAL` (`mode=1`). Stop Nav2, switch to `mode=2`, and restart G1 if necessary. |
| Poor obstacle avoidance | Inspect `/scan`, `laser` TF, the local costmap, speed limits, footprint, and the rear blind spot in RViz. |
