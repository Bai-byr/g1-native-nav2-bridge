# G1 原生 Nav2 桥接

[English](README.md) | [中文](README.zh-CN.md)

> [!IMPORTANT]
> 当前是 **坐标导航分支**。该分支新增带网格的地图坐标参考图、静态目标检查，
> 并支持不依赖 RViz 的命令行 `NavigateToPose` 导航。完整说明请阅读
> [坐标导航中文 README](README.coordinate-navigation.zh-CN.md) 或
> [英文 README](README.coordinate-navigation.md)。

## Demo：G1 原生导航与迁移 Nav2 对比

| G1 原生导航 | 迁移后的 ROS 2 Nav2 |
| :---: | :---: |
| ![G1 原生导航](docs/assets/g1_native_navigation_demo.png) | ![迁移后的 G1 Nav2 RViz 导航](docs/assets/g1_nav2_rviz_demo.png) |

左图是 G1 原生导航界面与路径，右图是本项目迁移 Nav2 的实机
`NavigateToPose` 过程：地图、TF、前置激光、全局规划器、控制器、代价地图和
Navigation 2 反馈均处于工作状态。该次导航随后由日志确认
`Goal succeeded`。

将智元 G1 的**原生地图与原生定位**接入 ROS 2 Nav2 的实验性桥接项目。它面向希望在 RViz 中发送目标、观察代价地图或研究 Nav2 规划与控制的开发者，同时保留 G1 厂商系统负责建图、地图管理和重定位。

> [!WARNING]
> 本项目会向真实机器人发送速度指令。仅在急停可用、场地清空且有人监护时测试；首个目标应为前方空旷处的 0.5–1.0 m。它不适用于生产部署，也未经所有 G1 固件版本验证。

## 项目边界

G1 有三种互斥的使用路线。一次运动任务只能选择其中一种，不能由两套系统同时控制底盘或发布同一条定位 TF。

| 路线 | 入口 | 适用场景 |
| --- | --- | --- |
| G1 原生 Web/HMI | 浏览器 HMI | 日常建图、地图管理、原厂导航验证 |
| G1 原生 ROS 2/GDK | `/hal/...` 服务或厂商 SDK | 自动化建图、重定位或原厂导航 |
| 本项目的迁移 Nav2 | ROS 2、Nav2、RViz | RViz 设点、代价地图、规划与避障研究 |

本仓库只实现第三条路线；它不重新实现 SLAM：

```text
G1 原生 Web HMI / GDK 建图
              │
              ▼
         G1 .smap 地图
              │  generate_g1_smap_nav2_map.py
              ▼
    Nav2 map.pgm + map.yaml

G1 原生定位 ─────────────► /odom 与 odom → base_link
G1 前置激光（UDP）────────► /scan
Nav2 /cmd_vel ───────────► G1 底盘速度接口
```

本仓库包含 `.smap` 到 Nav2 栅格地图的转换工具、G1 位置/激光/速度桥接节点，以及 Nav2 启动配置。它不包含 G1 厂商 GDK、固件、场地地图、标定数据或激光转发程序；也不使用 Livox、FAST-LIO、PCD 建图或 AMCL 作为定位来源。

完整的三条路线操作说明见 [G1 原生 Web / ROS 2 / Nav2 操作指南](docs/G1_原生Web_ROS2_Nav2操作指南.md)。

## 安全与互斥规则

- G1 Web 正在建图时，不要调用原生 ROS 2 的 `mapping_control`，也不要启动 Nav2。
- G1 原生 Web 或原生 ROS 2 正在导航时，不要启动本项目的 `navigation.sh`。
- Nav2 运行期间，只通过 RViz 的 **Nav2 Goal** 下发目标；不要同时从 Web/HMI 或 `/hal/nav/...` 下发原生导航目标。
- 不要同时启动其他定位器来发布 `map → odom`；本项目使用 G1 原生定位和固定地图对齐。
- 前置激光约覆盖 270°，机器人后方有感知盲区。避免自动倒车，或另行增加后方感知。

## 环境要求

- 智元 G1，且原生 `robot-service`、地图与重定位功能可用；
- 与当前固件匹配的 G1 运行时/GDK（通常位于 `/home/agi/app`）；
- Ubuntu 22.04 与 ROS 2 Humble；
- 可安全控制机器人，并准备好急停。

`genie_msgs` 与 `a2d_sdk` 由厂商运行时提供，不能由本仓库或 `rosdep` 安装。不要从未知来源复制 GDK 二进制。

## 安装与构建

在 G1 的 Ubuntu 主机（或具有匹配 GDK 的 Ubuntu 22.04 主机）执行：

```bash
git clone https://github.com/Bai-byr/g1-native-nav2-bridge.git
cd g1-native-nav2-bridge

# 首次安装依赖；会请求 sudo 权限
./env_install.sh --yes

# 编译工作空间
./scripts/build.sh

# 加载 ROS、G1 运行时和本项目环境，并检查结果
source scripts/ros_env.sh
./scripts/doctor.sh
```

若 G1 运行时不在默认位置，在每个 ROS 2 终端先设置：

```bash
export G1_APP_ROOT=/path/to/g1/app
source scripts/ros_env.sh
```

`doctor.sh` 应能列出 `robot_navigation`、`nav2_bringup`、`robot_state_publisher`。若提示找不到 `robot_navigation`，重新执行 `./scripts/build.sh` 后再次 `source scripts/ros_env.sh`。

## 使用 G1 原生系统建图并生成 Nav2 地图

1. 在 G1 Web HMI 或厂商 GDK 中切到手动模式，创建并保存地图。建图时应低速行驶、先做小闭环再逐步扩展；完成后在原生系统确认重定位正常。
2. 将导出的 `.smap` 文件放入本机临时目录，例如 `robot_data/g1_vendor_map/f1.smap`。该目录已被 Git 忽略；**不要提交场地地图**。
3. 转换为 Nav2 栅格地图：

```bash
python3 scripts/generate_g1_smap_nav2_map.py \
  --smap robot_data/g1_vendor_map/f1.smap \
  --pgm robot_data/maps/map.pgm \
  --min-component-cells 6
```

4. 根据命令输出的 `resolution` 与 `origin=(min_x, min_y)`，更新 `robot_data/maps/map.yaml`：

```yaml
image: map.pgm
resolution: <转换命令输出的 resolution>
origin: [<转换命令输出的 min_x>, <转换命令输出的 min_y>, 0.0]
```

转换工具仅生成 `map.pgm`；`map.yaml` 的分辨率和原点必须与对应 `.smap` 一致。它会移除小于 6 个栅格的孤立点簇，避免过度滤除墙体和固定障碍。

## 使用迁移 Nav2 导航

### 1. 启动前检查

在启动 Nav2 前，确认：

1. G1 已在当前 `.smap` 对应的原生地图上完成重定位，位置置信度和朝向正确；
2. 原生 Web/HMI 和原生 ROS 2 没有正在执行导航任务；
3. 上一次 Nav2 实例已停止，机器人周围无人员或障碍；
4. 前置激光转发服务已运行，并会把激光数据发送到本项目监听的 UDP 端口 `45557`。

仓库中的 [`deploy/g1-front-laser-forwarder.service`](deploy/g1-front-laser-forwarder.service) 是针对已部署的 G1 内置端转发程序的**示例服务文件**。其中的 `ExecStart`、目标 IP 和工作目录都必须按实际机器人网络与转发程序位置修改；转发程序本身不在本仓库中。

### 2. 启动 Nav2

```bash
source scripts/ros_env.sh
./navigation.sh
```

启动过程会：将 G1 切换为 `MANUAL`（`mode=1`）模式；桥接原生位置到 `/odom` 和 `odom → base_link`；将前置激光发布为 `/scan`；发布固定 `map → odom` 并启动 Nav2；将 `/cmd_vel` 转发到 G1 底盘。默认最大线速度和角速度均为 `0.20`。

在另一个终端检查传感器和里程计：

```bash
cd g1-native-nav2-bridge
source scripts/ros_env.sh
ros2 topic echo /scan --once
ros2 topic echo /odom --once
```

### 3. 在 RViz 发送目标

```bash
source scripts/ros_env.sh
rviz2 -d robot_xj_project.rviz
```

将固定坐标系设为 `map`。确认地图、机器人模型、TF 与 `LaserScan` 对齐后，使用 **Nav2 Goal** 发送前方空旷处的短距离目标。不要使用 `2D Pose Estimate` 覆盖 G1 原生定位。

### 4. 停止并恢复原生控制

1. 在运行 `navigation.sh` 的终端按 `Ctrl-C`，关闭 RViz，确认机器人静止；
2. 停止激光转发服务（若由 systemd 启动）；
3. 重新加载环境，并切回 G1 原生 `AUTO`（`mode=2`）模式：

```bash
source scripts/ros_env.sh
ros2 service call /hal/switch_nav_mode \
  genie_msgs/srv/AGVModeControl \
  "{header: {stamp: {sec: 0, nanosec: 0}, frame_id: ''}, mode: 2}"
```

若原生界面仍无法控制底盘，不要反复重启 Nav2；先确认机器人静止，必要时重启 G1 并验证原生手动控制。

## 常见问题

| 现象 | 检查方向 |
| --- | --- |
| 找不到 `genie_msgs` 或 `a2d_sdk` | 确认 G1 GDK 与当前固件匹配，设置 `G1_APP_ROOT` 后重新 `source scripts/ros_env.sh`。 |
| 没有 `/scan` | 检查内置端激光转发程序、UDP 端口 `45557`、目标 IP 和机器人网络。 |
| Nav2 无法加载地图 | 确认 `map.pgm` 存在，且 `map.yaml` 的 `image`、`resolution`、`origin` 与 `.smap` 输出一致。 |
| 地图、机器人或激光错位 | 停止 Nav2，在 G1 原生系统重新定位；检查 `map_to_odom_x`、`map_to_odom_y`、`map_to_odom_yaw`。 |
| G1 自带界面无法控制底盘 | Nav2 可能仍处于 `MANUAL`（`mode=1`）。停止 Nav2 后调用 `switch_nav_mode` 切回 `mode=2`；必要时重启 G1。 |
| 避障效果不理想 | 在 RViz 检查 `/scan`、`laser` TF、局部代价地图、速度限制与机器人 footprint；后方盲区不适合倒车。 |
