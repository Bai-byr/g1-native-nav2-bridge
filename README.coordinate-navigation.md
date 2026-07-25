# G1 Coordinate Navigation with Nav2

English | [中文](README.coordinate-navigation.zh-CN.md)

This project connects the native map, localization, front lidar, and motion
interface of an AgiBot G1 to ROS 2 Nav2. It enables map-coordinate navigation
from the command line, without requiring RViz to send a goal, while retaining
Nav2 global planning, local path tracking, costmaps, and dynamic obstacle
avoidance.

> [!WARNING]
> This project sends velocity commands to a physical robot. Test only with a
> working emergency stop, a clear operating area, and a safety observer. The
> first motion test should be a clear target approximately `0.4–0.5 m` in front
> of the robot at low speed. This is experimental software, not a production
> safety system.

## Demo: native G1 navigation vs migrated Nav2

| G1 native navigation | Migrated ROS 2 Nav2 |
| :---: | :---: |
| ![G1 native navigation](docs/assets/g1_native_navigation_demo.png) | ![Migrated G1 Nav2 navigation in RViz](docs/assets/g1_nav2_rviz_demo.png) |

The left image shows the native G1 navigation interface and route. The right
image was captured during a physical `NavigateToPose` run of this project. It
shows the migrated map, TF, front lidar, global planner, controller, costmaps,
and live Navigation 2 feedback. The navigation log later reported
`Goal succeeded`.

## Demo: map-coordinate reference

![G1 Nav2 map-coordinate reference](docs/assets/g1_coordinate_navigation_demo.png)

The project generates this reference directly from the active Nav2 map:

```bash
./map_coordinate_reference.sh
```

Legend:

- white: unoccupied cells in the static map, not a guarantee of reachability;
- black: walls or static obstacles;
- red line: `X=0`;
- blue line: `Y=0`;
- grey dashed lines: a `1 m` coordinate grid;
- horizontal axis: map X, increasing to the right;
- vertical axis: map Y, increasing upward.

The demo map has:

```text
X bounds: [-4.190, 13.170) m
Y bounds: [-4.332,  9.948) m
Size: 17.36 × 14.28 m
Resolution: 0.020 m/cell
```

These are raster bounds, not a fully navigable rectangle. Select a white point
inside the enclosing walls and leave clearance for the robot footprint,
costmap inflation, and live obstacles.

## Features

- converts a native G1 `.smap` into a Nav2 `map.pgm + map.yaml`;
- bridges native G1 localization to `/odom` and `odom -> base_link`;
- publishes the G1 front lidar as `/scan`;
- limits and forwards Nav2 `/cmd_vel` to the G1 base;
- uses NavFn for global path planning;
- uses DWB for local path tracking and dynamic obstacle avoidance;
- generates an annotated map with metric grid lines, axes, bounds, and a legend;
- checks a goal for raster bounds and static occupancy before sending it;
- sends a `NavigateToPose` goal from the command line;
- prints navigation feedback and supports timeout and cancellation.

## Architecture

```text
G1 Web HMI / GDK mapping
          │
          ▼
      G1 .smap
          │ generate_g1_smap_nav2_map.py
          ▼
  map.pgm + map.yaml ──────────────► Nav2 Map Server

G1 native localization ─► /odom + odom→base_link
G1 front lidar          ─► /scan
Nav2                    ─► /cmd_vel ─► G1 base bridge

map→odom→base_link→laser
          │
          ▼
NavFn global planning + DWB local control + costmap avoidance
```

The G1 native system remains responsible for:

- mapping;
- map management;
- relocalization on the native map;
- native localization output.

This project does not reimplement SLAM and does not use AMCL to overwrite G1
native localization. It bridges the native result into Nav2 and adds a
coordinate-goal workflow.

## Physical test status

The project completed a short-distance physical navigation test on a G1 on
2026-07-25:

```text
Nav2 accepted the goal
Global path planning succeeded
NavigateToPose returned SUCCEEDED
Recovery count was 0
Final linear and angular velocity were zero
G1 returned to native AUTO mode after shutdown
```

See the
[physical deployment and test record](docs/G1_坐标导航部署与实机测试记录_20260725.md)
for the detailed result.

## Repository layout

```text
.
├── navigation.sh
│   └── Start the G1 bridge nodes and Nav2
├── navigate_to_pose.sh
│   └── Validate and send one map-coordinate goal
├── map_coordinate_reference.sh
│   └── Generate/open the reference and validate coordinates
├── robot_state.sh
│   └── Inspect robot-related state
├── scripts/
│   ├── build.sh
│   ├── doctor.sh
│   ├── ros_env.sh
│   ├── generate_g1_smap_nav2_map.py
│   └── generate_map_coordinate_reference.py
├── src/robot_navigation/
│   ├── launch/g1_navigation.launch.py
│   └── scripts/
│       ├── g1_position_to_odom_node
│       ├── g1_front_laser_udp_scan_node
│       ├── g1_cmd_vel_cosine_bridge
│       ├── g1_switch_nav_mode_auto
│       └── g1_navigate_to_pose
├── robot_data/
│   ├── config/navigation.yaml
│   ├── maps/map.yaml
│   ├── maps/map.pgm
│   └── urdf/robot.urdf
├── deploy/
│   └── g1-front-laser-forwarder.service
└── docs/
    └── Operating guides and physical test records
```

## Requirements

- an AgiBot G1;
- working native `robot-service`, map management, and relocalization;
- a G1 runtime/GDK matching the installed firmware, normally `/home/agi/app`;
- Ubuntu 22.04;
- ROS 2 Humble;
- a configured G1 front-lidar forwarder;
- physical access to a working emergency stop.

`genie_msgs` and `a2d_sdk` come from the G1 vendor runtime and cannot be
installed with ordinary `rosdep`. Do not use vendor binaries from an unknown
source.

## Install and build

Place this project in its own directory on G1, for example:

```text
/home/agi/robot_xj_project_g1_coordinate_nav_20260725
```

Then run:

```bash
cd /home/agi/robot_xj_project_g1_coordinate_nav_20260725

# First-time system dependencies
./env_install.sh --yes

# Build the workspace
./scripts/build.sh

# Source and inspect the environment
source scripts/ros_env.sh
./scripts/doctor.sh
```

`doctor.sh` should find:

```text
robot_navigation
nav2_bringup
robot_state_publisher
```

If the G1 runtime is not in the default location:

```bash
export G1_APP_ROOT=/actual/path/to/g1/app
source scripts/ros_env.sh
```

## Prepare the map

If G1 is already relocalized on the native map matching
`robot_data/maps/map.pgm`, continue to the operating workflow.

After changing sites, create a matching Nav2 map again.

### 1. Map with the native G1 system

Use G1 Web HMI or the vendor GDK to map and save the site. Confirm that native
relocalization works before starting this project. Do not run this Nav2 stack
while native mapping is active.

### 2. Convert the `.smap`

Place the exported map in a temporary path such as:

```text
robot_data/g1_vendor_map/site.smap
```

Convert it:

```bash
python3 scripts/generate_g1_smap_nav2_map.py \
  --smap robot_data/g1_vendor_map/site.smap \
  --pgm robot_data/maps/map.pgm \
  --min-component-cells 6
```

### 3. Update `map.yaml`

Use the converter output:

```yaml
image: map.pgm
resolution: <actual resolution>
origin: [<min_x>, <min_y>, 0.0]
negate: 0
occupied_thresh: 0.65
free_thresh: 0.25
```

`map.pgm` and `map.yaml` must refer to the same map. Do not reuse the
resolution or origin from another site.

### 4. Regenerate the coordinate reference

```bash
./map_coordinate_reference.sh
```

## Operating workflow

Use two SSH terminals:

- Terminal 1 keeps Nav2 running;
- Terminal 2 inspects the pose, validates a coordinate, and sends the goal.

### Step 0: safety check

Before startup, verify:

1. the robot is in the site represented by the current map;
2. G1 has relocalized on that native map;
3. the native pose and heading are credible;
4. no native Web/HMI mapping or navigation task is active;
5. the previous Nav2 process has stopped;
6. the front-lidar forwarder is healthy;
7. people, cables, and temporary obstacles are clear of the robot;
8. the emergency stop can be triggered immediately.

Native G1 navigation and this Nav2 stack must never control the base
simultaneously.

### Step 1: start Nav2 in Terminal 1

```bash
cd /home/agi/robot_xj_project_g1_coordinate_nav_20260725
source scripts/ros_env.sh
./navigation.sh
```

Keep this terminal running. Startup:

1. switches G1 to external-control `MANUAL (mode=1)`;
2. publishes `/odom` and `odom -> base_link`;
3. receives the front lidar and publishes `/scan`;
4. publishes the map-alignment TF;
5. starts Nav2;
6. forwards `/cmd_vel` to the G1 base.

The base bridge limits both linear and angular speed to `0.20` by default.

### Step 2: verify data in Terminal 2

```bash
cd /home/agi/robot_xj_project_g1_coordinate_nav_20260725
source scripts/ros_env.sh

ros2 topic echo /scan --once
ros2 topic echo /odom --once
timeout 3 ros2 run tf2_ros tf2_echo map base_link
```

Proceed only when:

- `/scan` publishes data;
- `/odom` publishes data;
- `map -> base_link` returns a pose;
- the pose matches the robot's actual location on the reference.

### Step 3: read the current pose

```bash
timeout 3 ros2 run tf2_ros tf2_echo map base_link
```

Inspect:

```text
Translation: [X, Y, Z]
Rotation: ... RPY ...
```

For a motion test, choose a goal at least about `0.4–0.5 m` away. If the goal
is already within the goal tolerance, Nav2 correctly returns success without
moving.

### Step 4: open the reference and validate the goal

```bash
./map_coordinate_reference.sh --check <X> <Y>
```

Example:

```bash
./map_coordinate_reference.sh --check 1.20 -0.50
```

The command:

1. refreshes the coordinate-reference SVG;
2. opens it on the G1 graphical desktop;
3. pauses at the "press Enter" prompt;
4. lets the operator inspect the grid and obstacles;
5. performs the bounds and static-cell check after Enter is pressed.

Continue only if the output contains:

```text
state=free
```

Do not send the goal when the result is:

```text
state=occupied
state=unknown
outside the map
```

For a headless session:

```bash
./map_coordinate_reference.sh \
  --no-open \
  --check <X> <Y>
```

The static check catches obvious mistakes but does not prove reachability.
Nav2 still decides using map connectivity, the robot footprint, inflation
layers, and live lidar obstacles.

### Step 5: send the coordinate goal

After confirming `state=free`:

```bash
./navigate_to_pose.sh <X> <Y> <heading-degrees> \
  --navigation-timeout 60
```

Example:

```bash
./navigate_to_pose.sh 1.20 -0.50 90 \
  --navigation-timeout 60
```

The example demonstrates syntax only. Select every real goal from the current
pose, current map, and current site conditions.

| Argument | Meaning |
| --- | --- |
| `X` | X in the `map` frame, metres |
| `Y` | Y in the `map` frame, metres |
| `heading-degrees` | final yaw in degrees; defaults to `0°` |
| `--navigation-timeout 60` | cancel if unfinished after 60 seconds |

Heading convention:

```text
0°   -> map +X
90°  -> map +Y
180° -> map -X
-90° -> map -Y
```

The client:

1. prints the map bounds;
2. rejects an out-of-bounds goal;
3. rejects a goal on a static obstacle;
4. waits for `/navigate_to_pose`;
5. sends the goal;
6. prints remaining distance, elapsed time, and recovery count;
7. exits with the final navigation result.

### Step 6: interpret the result

A normal run contains:

```text
Waiting for Nav2 action server /navigate_to_pose
Sending goal
Navigation goal accepted
Navigating: remaining=...
Navigation succeeded
```

If it immediately prints:

```text
Navigating: remaining=0.00 m
Navigation succeeded
```

the robot is usually already within the goal tolerance. This configuration
uses an XY tolerance of approximately `0.20 m`. Query `map -> base_link` and
choose a farther but still safe target.

### Step 7: cancel or shut down

To cancel an active goal, press `Ctrl-C` in the `navigate_to_pose.sh` terminal.
The client requests cancellation from Nav2.

At the end of the test:

1. let the goal finish or cancel it;
2. press `Ctrl-C` in the `navigation.sh` terminal;
3. wait for the bridge processes to exit;
4. verify both linear and angular velocity are zero;
5. restore native G1 `AUTO (mode=2)`.

Restore native mode:

```bash
source scripts/ros_env.sh
ros2 service call /hal/switch_nav_mode \
  genie_msgs/srv/AGVModeControl \
  "{header: {stamp: {sec: 0, nanosec: 0}, frame_id: ''}, mode: 2}"
```

## Short operating checklist

After installation, build, map setup, and lidar forwarding are complete:

```text
1. Relocalize in the native G1 system
2. Terminal 1: ./navigation.sh
3. Terminal 2: query map -> base_link
4. Terminal 2: ./map_coordinate_reference.sh --check X Y
5. Confirm state=free
6. Terminal 2: ./navigate_to_pose.sh X Y YAW --navigation-timeout 60
7. Observe the robot and remain ready to use the emergency stop
8. Stop Nav2, verify zero velocity, and restore AUTO
```

## Optional RViz debugging

RViz is not required for coordinate goals. To inspect TF, lidar, or costmaps:

```bash
source scripts/ros_env.sh
rviz2 -d robot_xj_project.rviz
```

Set the fixed frame to `map`. Do not use **2D Pose Estimate** to overwrite G1
native localization.

## Troubleshooting

| Symptom | Cause and action |
| --- | --- |
| Missing `genie_msgs` or `a2d_sdk` | Check that the G1 GDK matches the firmware; set `G1_APP_ROOT` and source the environment again. |
| No `/scan` | Check the internal lidar forwarder, UDP port `45557`, target IP, and robot network. |
| No `/odom` | Check native G1 localization and its SDK pose output. |
| Missing `map -> base_link` | Check `/odom`, `odom -> base_link`, and the fixed `map -> odom`. |
| Nav2 cannot load the map | Confirm `map.pgm` exists and `map.yaml` has the correct path, resolution, and origin. |
| Wrong reference bounds | Ensure Nav2 and the reference use the same `map.yaml`; regenerate after a map change. |
| Goal rejected by the client | The goal is outside the map or on an `occupied/unknown` cell; choose another safe white area. |
| Waiting indefinitely for the action server | Confirm `navigation.sh` is running and `/navigate_to_pose` exists. |
| Success without motion | The goal may be within the approximately `0.20 m` tolerance; query the current pose first. |
| A path exists but the robot does not move | Check `/cmd_vel`, the base bridge, G1 `MANUAL` mode, and speed limits. |
| Map, robot, or lidar are misaligned | Stop Nav2, relocalize natively, and check map-alignment parameters. |
| Local planning fails | Check footprint, inflation, free space around the goal, and live lidar obstacles. |
| Native G1 UI cannot control the base | Stop Nav2 and restore `AUTO (mode=2)`. |

Useful diagnostics:

```bash
ros2 topic echo /scan --once
ros2 topic echo /odom --once
ros2 topic echo /cmd_vel --once
ros2 action list
ros2 node list
timeout 3 ros2 run tf2_ros tf2_echo map base_link
```

## Control exclusivity and safety limits

- Do not start Nav2 while G1 Web mapping is active.
- Do not start this project while native G1 navigation is active.
- Do not send native Web/HMI goals while this Nav2 stack is running.
- Do not run a second publisher for `map -> odom`.
- The front lidar covers approximately 270°, leaving a rear blind spot.
- Avoid autonomous reversing unless reliable rear sensing is added.
- Keep a safety observer ready to use the emergency stop.

## Related documentation

- [Chinese coordinate-navigation operating guide](docs/G1_原生Web_ROS2_Nav2操作指南_坐标导航.md)
- [G1 Nav2 migration summary](docs/G1_Nav2_迁移项目总结_坐标导航.md)
- [Physical deployment and test record](docs/G1_坐标导航部署与实机测试记录_20260725.md)

## Project boundaries

This experimental G1/Nav2 bridge does not include:

- the G1 vendor GDK or firmware;
- the original site `.smap`;
- the G1 internal lidar-forwarding program;
- an automatic mapping or map-management UI;
- a production-grade fail-safe system;
- compatibility guarantees for every G1 firmware release.

After changing firmware, maps, lidar mounting, or base interfaces, revalidate
TF, map alignment, command direction, footprint, obstacle clearance, and stop
behavior.
