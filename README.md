# G1 Native Nav2 Bridge

将智元 G1 的**原生地图与定位能力**接入 ROS 2 Nav2 的实验性桥接项目。它适合希望使用 Nav2 任务规划、RViz 目标点和代价地图，同时继续使用 G1 厂商原生建图与重定位的开发者。

> [!WARNING]
> 本项目直接向真实机器人发送速度指令。请只在具备急停、清晰活动范围和安全监护的场地测试；第一次只发送 0.5–1 m 的短距离目标。它不适用于生产部署，也未经所有 G1 固件版本验证。

## 它做什么

G1 的建图、地图管理与重定位由原生 Web HMI/GDK 完成。本项目不重新实现 SLAM，而是把原生系统的数据转换为 Nav2 可以使用的地图、坐标和传感器输入：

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

本仓库包含：

- 将 G1 `.smap` 中的占据点导出为 Nav2 `map.pgm` 的工具；
- G1 位置、前置激光和速度指令的 ROS 2 桥接节点；
- 启动 Nav2、RViz 和常用环境检查脚本。

本仓库**不包含** G1 厂商 GDK、固件、地图、标定数据或场地日志；请根据厂商许可自行获取和使用它们。它也不使用 Livox、FAST-LIO、PCD 建图或 AMCL 作为定位来源。

## 环境要求

- 智元 G1，且原生 `robot-service`、地图与重定位功能可用；
- 已安装并与机器人固件匹配的 G1 运行时/GDK（通常在 `/home/agi/app`）；
- Ubuntu 22.04 与 ROS 2 Humble；
- 已能安全控制机器人，并准备好急停。

> `genie_msgs` 和 `a2d_sdk` 来自厂商运行时，不能由本仓库或 `rosdep` 安装。不要从未知机器复制 GDK 二进制。

## 安装

```bash
git clone https://github.com/Bai-byr/g1-native-nav2-bridge.git
cd g1-native-nav2-bridge

# 首次在 Ubuntu 22.04 / ROS 2 Humble 主机上运行；会请求 sudo 权限
./env_install.sh --yes

# 编译工作空间
./scripts/build.sh

# 加载 ROS、G1 运行时和本项目环境，并检查结果
source scripts/ros_env.sh
./scripts/doctor.sh
```

若 G1 运行时不在默认位置，请在每个终端先设置：

```bash
export G1_APP_ROOT=/path/to/g1/app
source scripts/ros_env.sh
```

`doctor.sh` 应至少列出 `robot_navigation`、`nav2_bringup`、`robot_state_publisher`，以及将要使用的 `map.yaml`/`map.pgm`。

## 从 G1 原生地图生成 Nav2 地图

1. 在 G1 Web HMI 或厂商 GDK 中创建地图、低速完成闭环并保存；不要在原生系统正在建图时启动 Nav2。
2. 在 G1 原生系统中确认这张地图能够完成重定位。
3. 将导出的 `.smap` 文件放入本机临时目录，例如 `robot_data/g1_vendor_map/f1.smap`。该目录已被 Git 忽略，**不要提交场地地图**。
4. 执行转换：

```bash
python3 scripts/generate_g1_smap_nav2_map.py \
  --smap robot_data/g1_vendor_map/f1.smap \
  --pgm robot_data/maps/map.pgm \
  --min-component-cells 6
```

5. 根据转换命令输出的 `resolution` 与 `origin=(min_x, min_y)`，检查并更新 `robot_data/maps/map.yaml`：

```yaml
image: map.pgm
resolution: <转换命令输出的 resolution>
origin: [<转换命令输出的 min_x>, <转换命令输出的 min_y>, 0.0]
```

脚本只生成 `map.pgm`；`map.yaml` 记录的是该场地地图的分辨率和原点，必须与 `.smap` 一致。

## 启动导航

启动前，请在 G1 原生系统中选择同一张 `.smap` 地图并完成重定位，确认没有 G1 原生导航任务正在控制底盘。随后运行：

```bash
./navigation.sh
```

该命令会：

1. 将 G1 切换至允许外部速度控制的模式；
2. 启动原生位置到 `/odom` 的桥接和 `odom → base_link`；
3. 接收前置激光 UDP 数据并发布 `/scan`；
4. 启动 Nav2，并将 `/cmd_vel` 转发给 G1 底盘。

在另一终端中检查关键数据：

```bash
cd g1-native-nav2-bridge
source scripts/ros_env.sh
ros2 topic echo /scan --once
ros2 topic echo /odom --once
```

如需在 RViz 中发送目标：

```bash
rviz2 -d robot_xj_project.rviz
```

将固定坐标系设为 `map`，确认机器人模型、激光和地图对齐后，使用 **Nav2 Goal** 发送短距离目标。停止时在启动终端按 `Ctrl-C`，并在 G1 原生界面恢复合适的控制模式。

## 常见问题

| 现象 | 检查方向 |
| --- | --- |
| 编译时找不到 `genie_msgs` 或 `a2d_sdk` | 确认 G1 GDK 已正确安装，设置 `G1_APP_ROOT` 后重新 `source scripts/ros_env.sh`。 |
| 没有 `/scan` | 检查前置激光是否在运行、UDP 端口 `45557` 是否被占用，以及机器人网络配置。 |
| Nav2 无法加载地图 | 确认 `map.pgm` 存在，并使 `map.yaml` 的 `image`、`resolution`、`origin` 与 `.smap` 输出一致。 |
| RViz 中地图、机器人或激光错位 | 确认 G1 已在同一张原生地图上重定位；必要时调整启动参数 `map_to_odom_x`、`map_to_odom_y`、`map_to_odom_yaw`。 |
| 出现重复 `map → odom` TF 警告 | 不要同时运行 G1 原生导航与其他定位器。项目配置已禁止 AMCL 发布该 TF，`map → odom` 由 G1 原生地图对齐参数提供。 |

## 相关文档

- [G1 原生建图与 Nav2 的工作流及安全说明](docs/G1_NATIVE_MAPPING_AND_NAV2.md)

## 许可证

当前仓库尚未添加许可证。公开可见不等于允许他人复制、修改或再分发；在确认所有代码和第三方依赖的授权范围后，再选择合适的许可证。
