# G1 Nav2 坐标导航

[English](README.coordinate-navigation.md) | 中文

这是一个面向智元 G1 机器人的 ROS 2 Nav2 坐标导航项目。项目保留 G1
原生系统负责建图和重定位，将原生位置、前置激光和底盘控制接入 Nav2，
从而可以在不依赖 RViz 发送目标的情况下，直接输入地图坐标完成路径规划、
路径跟踪和动态避障。

> [!WARNING]
> 本项目会向真实机器人发送速度指令。仅可在急停可用、场地清空且有人监护
> 时测试。第一次运动应选择机器人前方约 `0.4～0.5 m` 的空旷目标，并保持
> 低速。请勿将本实验代码直接用于无人监管或生产环境。

## Demo：G1 原生导航与迁移 Nav2 对比

| G1 原生导航 | 迁移后的 ROS 2 Nav2 |
| :---: | :---: |
| ![G1 原生导航](docs/assets/g1_native_navigation_demo.png) | ![迁移后的 G1 Nav2 RViz 导航](docs/assets/g1_nav2_rviz_demo.png) |

左图是 G1 原生导航界面与路径，右图是本项目迁移 Nav2 的实机
`NavigateToPose` 过程，展示了迁移后的地图、TF、前置激光、全局规划器、
控制器、代价地图和实时 Navigation 2 反馈。该次导航随后由日志确认
`Goal succeeded`。

## Demo：地图坐标参考图

![G1 Nav2 地图坐标参考图](docs/assets/g1_coordinate_navigation_demo.png)

参考图由项目中的地图自动生成：

```bash
./map_coordinate_reference.sh
```

图中元素含义：

- 白色：静态地图中的未占用栅格，但不代表一定可达；
- 黑色：墙体或静态障碍；
- 红线：`X=0`；
- 蓝线：`Y=0`；
- 灰色虚线：间距为 `1 m` 的坐标网格；
- 横轴：地图 X 坐标，向右增大；
- 纵轴：地图 Y 坐标，向上增大。

当前示例地图参数：

```text
X 范围：[-4.190, 13.170) m
Y 范围：[-4.332,  9.948) m
尺寸：17.36 × 14.28 m
分辨率：0.020 m/格
```

这里给出的是栅格地图外边界，不是整个矩形都能导航。目标点应选择围墙内部
的白色区域，并为机器人 footprint、代价地图膨胀层和现场动态障碍预留安全
距离。

## 项目功能

- 将 G1 原生 `.smap` 地图转换为 Nav2 的 `map.pgm + map.yaml`；
- 将 G1 原生位置接入 `/odom` 和 `odom -> base_link`；
- 将 G1 前置激光接入 `/scan`；
- 将 Nav2 `/cmd_vel` 安全限幅后转发到底盘；
- 使用 NavFn 完成全局路径规划；
- 使用 DWB 完成局部路径跟踪与动态避障；
- 自动生成带米制坐标网格和图例的参考图；
- 在发送目标前检查坐标是否越界或位于静态障碍；
- 通过命令行发送 `NavigateToPose` 目标并显示导航反馈；
- 支持导航超时、目标取消和导航结果退出码。

## 工作原理

```text
G1 Web HMI / GDK 建图
          │
          ▼
      G1 .smap
          │ generate_g1_smap_nav2_map.py
          ▼
  map.pgm + map.yaml ──────────────► Nav2 Map Server

G1 原生定位 ─► /odom + odom→base_link
G1 前置激光 ─► /scan
Nav2          ─► /cmd_vel ─► G1 底盘桥

map→odom→base_link→laser
          │
          ▼
NavFn 全局规划 + DWB 局部控制 + Costmap 避障
```

本项目不重新实现 SLAM，也不使用 AMCL 覆盖 G1 的原生定位。G1 原生系统仍然
负责：

- 建图；
- 地图管理；
- 在原生地图中的重定位；
- 原生定位数据输出。

本项目负责把这些结果接入 ROS 2 Nav2，并提供坐标目标操作入口。

## 实机验证状态

本项目已于 2026-07-25 在 G1 和实际建图场地完成短距离导航测试：

```text
目标被 Nav2 接受
全局路径规划成功
NavigateToPose 返回 SUCCEEDED
恢复行为次数为 0
最终速度归零
停止后成功恢复 G1 AUTO 模式
```

详细记录见：

[G1 坐标导航部署与实机测试记录](docs/G1_坐标导航部署与实机测试记录_20260725.md)

## 项目目录

```text
.
├── navigation.sh
│   └── 启动 G1 桥接节点与 Nav2
├── navigate_to_pose.sh
│   └── 检查并发送一个 map 坐标目标
├── map_coordinate_reference.sh
│   └── 生成、弹出参考图并检查坐标
├── robot_state.sh
│   └── 查看机器人相关状态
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
    └── 使用指南与实机测试记录
```

## 环境要求

- 智元 G1；
- G1 原生 `robot-service`、地图和重定位功能正常；
- 与当前固件匹配的 G1 运行时/GDK，默认位于 `/home/agi/app`；
- Ubuntu 22.04；
- ROS 2 Humble；
- G1 前置激光转发程序已配置；
- 机器人急停和人工监护条件具备。

`genie_msgs` 和 `a2d_sdk` 由 G1 厂商运行时提供，不能通过普通 `rosdep`
安装。不要从未知来源复制厂商二进制。

## 安装和构建

把本项目作为独立目录放到 G1，例如：

```text
/home/agi/robot_xj_project_g1_coordinate_nav_20260725
```

进入项目并执行：

```bash
cd /home/agi/robot_xj_project_g1_coordinate_nav_20260725

# 首次安装系统依赖
./env_install.sh --yes

# 编译
./scripts/build.sh

# 加载环境并检查
source scripts/ros_env.sh
./scripts/doctor.sh
```

`doctor.sh` 应能找到：

```text
robot_navigation
nav2_bringup
robot_state_publisher
```

如果 G1 运行时不在默认路径：

```bash
export G1_APP_ROOT=/实际路径/g1/app
source scripts/ros_env.sh
```

## 地图准备

如果机器人已经在与 `robot_data/maps/map.pgm` 对应的原生地图中完成重定位，
可以直接进入“使用流程”。

更换场地后，应重新生成匹配的 Nav2 地图。

### 1. 使用 G1 原生系统建图

在 G1 Web HMI 或厂商 GDK 中完成建图、保存地图，并确认原生重定位正常。
建图期间不要同时启动本项目的 Nav2。

### 2. 转换 `.smap`

将导出的地图放入临时目录，例如：

```text
robot_data/g1_vendor_map/site.smap
```

转换：

```bash
python3 scripts/generate_g1_smap_nav2_map.py \
  --smap robot_data/g1_vendor_map/site.smap \
  --pgm robot_data/maps/map.pgm \
  --min-component-cells 6
```

### 3. 更新 `map.yaml`

根据转换程序输出，更新：

```yaml
image: map.pgm
resolution: <实际分辨率>
origin: [<min_x>, <min_y>, 0.0]
negate: 0
occupied_thresh: 0.65
free_thresh: 0.25
```

`map.pgm` 与 `map.yaml` 必须来自同一张地图，`resolution` 和 `origin` 不可
沿用其他场地的数据。

### 4. 重新生成参考图

```bash
./map_coordinate_reference.sh
```

## 使用流程

建议打开两个 SSH 终端：

- 终端 1：持续运行 Nav2；
- 终端 2：查看当前位置、检查坐标并发送目标。

### 第 0 步：安全检查

启动前确认：

1. 机器人位于当前地图对应的场地；
2. G1 已在原生地图中完成重定位；
3. 原生定位位置和朝向可信；
4. 原生 Web/HMI 没有正在执行建图或导航；
5. 上一次 Nav2 已停止；
6. 激光转发程序正常；
7. 机器人周围没有人员、线缆和临时障碍；
8. 急停可以立即触发。

G1 原生导航和本项目 Nav2 不可同时控制底盘。

### 第 1 步：终端 1 启动 Nav2

```bash
cd /home/agi/robot_xj_project_g1_coordinate_nav_20260725
source scripts/ros_env.sh
./navigation.sh
```

这个终端应保持运行。启动过程会：

1. 将 G1 切换到 Nav2 所需的 `MANUAL (mode=1)`；
2. 发布 `/odom` 和 `odom -> base_link`；
3. 接收前置激光并发布 `/scan`；
4. 发布地图对齐 TF；
5. 启动 Nav2；
6. 把 `/cmd_vel` 转发到 G1 底盘。

默认底盘桥最大线速度和角速度均限制为 `0.20`。

### 第 2 步：终端 2 检查数据

```bash
cd /home/agi/robot_xj_project_g1_coordinate_nav_20260725
source scripts/ros_env.sh

ros2 topic echo /scan --once
ros2 topic echo /odom --once
timeout 3 ros2 run tf2_ros tf2_echo map base_link
```

必须满足：

- `/scan` 能收到数据；
- `/odom` 能收到数据；
- `map -> base_link` 能输出当前位置；
- 位置与机器人在参考图中的实际位置一致。

### 第 3 步：查看当前位置

```bash
timeout 3 ros2 run tf2_ros tf2_echo map base_link
```

查看输出：

```text
Translation: [X, Y, Z]
Rotation: ... RPY ...
```

运动测试目标应距离当前位置至少约 `0.4～0.5 m`。如果目标在当前位置的到点
容差内，Nav2 会直接返回成功，机器人不会运动。

### 第 4 步：弹出参考图并检查目标

```bash
./map_coordinate_reference.sh --check <X> <Y>
```

例如：

```bash
./map_coordinate_reference.sh --check 1.20 -0.50
```

执行顺序：

1. 更新坐标参考 SVG；
2. 在 G1 图形桌面弹出参考图；
3. 终端停在“按 Enter 继续检查”；
4. 查看网格并确认目标位置；
5. 回到终端按 Enter；
6. 程序检查坐标边界和静态栅格状态。

允许继续的输出应包含：

```text
state=free
```

以下情况不要发送目标：

```text
state=occupied
state=unknown
outside the map
```

无图形桌面或不需要弹窗时：

```bash
./map_coordinate_reference.sh \
  --no-open \
  --check <X> <Y>
```

静态地图检查只能排除明显错误，不能证明路径一定可达。最终仍由 Nav2 根据
机器人 footprint、膨胀层、实时激光和地图连通性决定是否能够到达。

### 第 5 步：发送坐标目标

确认目标为 `state=free` 后：

```bash
./navigate_to_pose.sh <X> <Y> <朝向角度> \
  --navigation-timeout 60
```

例如：

```bash
./navigate_to_pose.sh 1.20 -0.50 90 \
  --navigation-timeout 60
```

示例坐标只说明命令格式。每次都必须根据机器人当前位置、当前地图和现场障碍
重新选择目标。

参数含义：

| 参数 | 含义 |
| --- | --- |
| `X` | `map` 坐标系 X，单位为米 |
| `Y` | `map` 坐标系 Y，单位为米 |
| `朝向角度` | 到达后的 yaw，单位为度；省略时为 `0°` |
| `--navigation-timeout 60` | 60 秒未完成则取消目标 |

朝向约定：

```text
0°   -> 地图 +X
90°  -> 地图 +Y
180° -> 地图 -X
-90° -> 地图 -Y
```

目标客户端会依次：

1. 显示地图坐标范围；
2. 检查目标是否越界；
3. 检查目标是否落在静态障碍上；
4. 等待 `/navigate_to_pose`；
5. 发送目标；
6. 显示剩余距离、经过时间和恢复次数；
7. 输出最终结果。

### 第 6 步：判断结果

正常导航过程：

```text
Waiting for Nav2 action server /navigate_to_pose
Sending goal
Navigation goal accepted
Navigating: remaining=...
Navigation succeeded
```

如果目标刚接受就显示：

```text
Navigating: remaining=0.00 m
Navigation succeeded
```

通常表示机器人已经位于目标容差内，而不是机器人控制失败。当前位置容差约为
`0.20 m`。重新查询 `map -> base_link`，选择一个更远但安全的目标即可。

### 第 7 步：取消或停止

取消正在执行的目标：

```text
在 navigate_to_pose.sh 终端按 Ctrl+C
```

客户端会请求 Nav2 取消目标。

测试结束后：

1. 确认目标已完成或取消；
2. 在 `navigation.sh` 终端按 `Ctrl+C`；
3. 等待所有桥接节点退出；
4. 确认机器人线速度和角速度均为零；
5. 将 G1 切回原生 `AUTO (mode=2)`。

恢复原生模式：

```bash
source scripts/ros_env.sh
ros2 service call /hal/switch_nav_mode \
  genie_msgs/srv/AGVModeControl \
  "{header: {stamp: {sec: 0, nanosec: 0}, frame_id: ''}, mode: 2}"
```

## 最短操作清单

已经完成安装、编译、地图配置和激光转发后，每次使用只需：

```text
1. G1 原生系统完成重定位
2. 终端 1：./navigation.sh
3. 终端 2：查询 map -> base_link
4. 终端 2：./map_coordinate_reference.sh --check X Y
5. 确认 state=free
6. 终端 2：./navigate_to_pose.sh X Y YAW --navigation-timeout 60
7. 观察机器人并准备急停
8. 完成后停止 Nav2，确认速度归零并恢复 AUTO
```

## 可选：使用 RViz 调试

坐标目标不需要 RViz。如果需要查看 TF、激光或代价地图：

```bash
source scripts/ros_env.sh
rviz2 -d robot_xj_project.rviz
```

将固定坐标系设为 `map`。本项目使用 G1 原生定位，不要使用 RViz 的
**2D Pose Estimate** 覆盖原生定位。

## 常见问题

| 现象 | 原因和处理 |
| --- | --- |
| 找不到 `genie_msgs` 或 `a2d_sdk` | 检查 G1 GDK 是否与固件匹配；设置 `G1_APP_ROOT` 后重新加载环境。 |
| 没有 `/scan` | 检查内置端激光转发程序、UDP 端口 `45557`、目标 IP 和机器人网络。 |
| 没有 `/odom` | 检查 G1 原生定位是否正常、定位 SDK 是否能输出数据。 |
| `map -> base_link` 不存在 | 检查 `/odom`、`odom -> base_link` 和固定 `map -> odom`。 |
| Nav2 无法加载地图 | 确认 `map.pgm` 存在，且 `map.yaml` 的路径、分辨率和原点正确。 |
| 参考图范围不正确 | 确认参考图和 Nav2 使用同一个 `map.yaml`；地图变化后重新生成参考图。 |
| 目标被脚本拒绝 | 目标越界，或落在 `occupied/unknown` 栅格；重新选择安全白色区域。 |
| 一直等待 action server | 确认 `navigation.sh` 正在运行，并检查 `/navigate_to_pose`。 |
| 显示成功但机器人没动 | 目标可能已位于约 `0.20 m` 的到点容差内；先查询当前位置。 |
| 有路径但机器人不动 | 检查 `/cmd_vel`、底盘桥、G1 `MANUAL` 模式和速度限幅。 |
| 地图、机器人或激光错位 | 停止 Nav2，在 G1 原生系统重新定位，并检查地图对齐参数。 |
| 局部规划失败 | 检查 footprint、膨胀层、目标周围空间和实时激光障碍。 |
| G1 原生界面无法控制 | 停止 Nav2，并将模式恢复为 `AUTO (mode=2)`。 |

常用诊断命令：

```bash
ros2 topic echo /scan --once
ros2 topic echo /odom --once
ros2 topic echo /cmd_vel --once
ros2 action list
ros2 node list
timeout 3 ros2 run tf2_ros tf2_echo map base_link
```

## 控制互斥与安全限制

- G1 Web 正在建图时，不要启动 Nav2；
- G1 原生导航正在执行任务时，不要启动本项目；
- Nav2 运行时，不要从 Web/HMI 再发送原生导航目标；
- 不要启动第二个节点发布 `map -> odom`；
- 前置激光约覆盖 270°，机器人后方存在感知盲区；
- 避免自动倒车，除非增加可靠的后向感知；
- 运行期间必须有人监护并能够触发急停。

## 相关文档

- [G1 原生 Web / ROS 2 / Nav2 坐标导航操作指南](docs/G1_原生Web_ROS2_Nav2操作指南_坐标导航.md)
- [G1 Nav2 迁移项目总结](docs/G1_Nav2_迁移项目总结_坐标导航.md)
- [G1 坐标导航部署与实机测试记录](docs/G1_坐标导航部署与实机测试记录_20260725.md)

## 项目边界

本项目属于实验性 G1/Nav2 桥接工程，当前不包含：

- G1 厂商 GDK 和固件；
- 场地 `.smap` 原始地图；
- G1 内置端激光转发程序；
- 自动建图或地图管理界面；
- 生产级故障安全系统；
- 对所有 G1 固件版本的兼容性保证。

如更换机器人固件、地图、激光安装方式或底盘接口，应重新验证 TF、地图对齐、
速度方向、footprint、避障距离和停止行为。
