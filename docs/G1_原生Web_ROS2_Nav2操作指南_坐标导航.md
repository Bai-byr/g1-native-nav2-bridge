# G1 原生 Web / ROS 2 / Nav2 坐标导航操作指南

> 本文档是坐标导航项目的独立副本；原始
> `G1_原生Web_ROS2_Nav2操作指南.md` 保持不变。

本文件是仓库内的可公开副本，用于说明 G1 的三种工作路线。它不包含某台机器人专用的 IP 地址、账号、绝对路径或场地地图；请按实际 G1 网络和厂商运行时调整文中的占位符。

> [!WARNING]
> 以下命令会影响真实机器人。运动前确认急停可用、场地清空、机器人当前地图与现场一致。首次目标距离限制在 0.5–1.0 m，且全程应有人监护。

## 1. 三种工作路线

| 路线 | 入口 | 使用的算法 | 适合场景 |
| --- | --- | --- | --- |
| A. 原生 Web | G1 浏览器 HMI | G1 原厂建图、定位、导航 | 日常建图、地图管理、原厂功能验证 |
| B. 原生 ROS 2 | `/hal/...` 服务或 GDK Python SDK | G1 原厂建图、定位、导航 | 自动化脚本、批量操作、程序化下发原厂任务 |
| C. 迁移 Nav2 | 本仓库、ROS 2、命令行或 RViz | G1 原生地图/定位 + Nav2 规划、控制与代价地图 | 坐标设点、规划与避障研究 |

三条路线共享同一个底盘和 G1 原生地图，**不能同时控制机器人**。

- Web 已开始扫图时，不要再调用 `/hal/slam/mapping_control` 开始建图。
- 原生 Web 或原生 ROS 2 正在导航时，不要启动迁移 Nav2。
- Nav2 正在运行时，不要从 Web/HMI 或 `/hal/nav/...` 再下发原生导航目标。
- 不要同时运行两个定位器来发布 `map → odom`。
- 本项目不使用 Livox；不要为了本项目启动 `livox_driver.sh`。

## 2. 通用安全与环境

### 2.1 每次运动前

1. 急停按钮可用，现场人员知道如何立即停止机器人。
2. 首次使用空旷区域和 0.5–1.0 m 的短距离目标。
3. 清除人员、线缆、台阶和易倒物；确认目标地图与当前场地一致。
4. 检查 G1 原生定位的置信度、位置和朝向均正常。

G1 前置激光约覆盖 270°，后方存在感知盲区。迁移 Nav2 默认最大线速度和角速度均为 `0.20`；不要为测试而关闭机器人原生的物理保护。

### 2.2 模式定义

| `mode` | 含义 | 用途 |
| ---: | --- | --- |
| `1` | `MANUAL` | 外部手动控制、建图、迁移 Nav2 接管底盘 |
| `2` | `AUTO` | G1 原生 Web/HMI 或原生 ROS 2 导航 |

### 2.3 在机器人端加载环境

以下命令应在 G1 的 Ubuntu 主机执行。先进入本仓库目录：

```bash
cd <workspace>/g1-native-nav2-bridge
source scripts/ros_env.sh
```

验证环境：

```bash
echo "$ROS_DISTRO"
ros2 pkg prefix robot_navigation
```

预期 ROS 版本为 `humble`。若找不到 `robot_navigation`，执行：

```bash
./scripts/build.sh
source scripts/ros_env.sh
```

## 3. 路线 A：G1 原生 Web/HMI

此路线不需要启动 `navigation.sh`、RViz、Nav2 或 Livox。

### 3.1 访问 HMI

从操作电脑通过 SSH 隧道访问 G1 内部 HMI 时，使用实际网络地址替换占位符：

```bash
ssh -N \
  -L 18080:<HMI_HOST>:8080 \
  -L 2551:<HMI_HOST>:2551 \
  -L 6001:<HMI_HOST>:6001 \
  <G1_USER>@<G1_HOST>
```

浏览器打开 `http://127.0.0.1:18080`。页面可以打开但登录后不刷新时，确认 SSH 隧道仍在运行，且 `2551`、`6001` 没有遗漏。

### 3.2 Web 建图

1. 在 HMI 中将机器人切为手动模式。
2. 在地图管理中创建 SLAM 地图，确认选中正确机器人后开始扫图。
3. 手动低速驾驶：先在起点附近完成小闭环，再逐步扩展，最后回到起点附近形成大闭环。
4. 停止扫图并等待解析完成；擦除人员、车辆和临时物料等动态障碍，保留墙体和固定设备。
5. 保存并上传地图，然后检查地图是否有重影、断裂或明显错误的通道宽度。

### 3.3 Web 原生导航

选择正确地图，完成重定位，确认机器人图标与真实位置、朝向一致后，切换为自动模式并先下发短距离目标。路线结束后保持原生自动模式；若要切到 Nav2，请先停止原生任务。

## 4. 路线 B：G1 原生 ROS 2 / GDK

此路线仍使用 G1 原厂算法，不要启动迁移 Nav2。

### 4.1 检查原生接口

```bash
source scripts/ros_env.sh

ros2 service list | grep -E \
"/hal/switch_nav_mode|/hal/slam/mapping_control|/hal/map/switch_map|/hal/loc/relocalize|/hal/nav/navigate_to_pose"

ros2 topic list | grep -E "/hal/position|/hal/map|/hal/batt_state"
```

若接口不存在，先检查与当前固件匹配的原生 `robot-service` 是否正常运行。不同固件的字段可能不同；首次调用前请查询真实接口：

```bash
ros2 service type /hal/switch_nav_mode
ros2 interface show genie_msgs/srv/AGVModeControl
```

### 4.2 原生建图

切到手动模式：

```bash
ros2 service call /hal/switch_nav_mode \
  genie_msgs/srv/AGVModeControl \
  "{header: {stamp: {sec: 0, nanosec: 0}, frame_id: ''}, mode: 1}"
```

开始建图：

```bash
MAP_NAME="map_$(date +%Y%m%d_%H%M%S)"

ros2 service call /hal/slam/mapping_control \
  genie_msgs/srv/AGVMappingControl \
  "{header: {stamp: {sec: 0, nanosec: 0}, frame_id: ''}, control: 1, save_map: false, map_name: '${MAP_NAME}'}"
```

完成低速闭环扫描后，停止并保存：

```bash
ros2 service call /hal/slam/mapping_control \
  genie_msgs/srv/AGVMappingControl \
  "{header: {stamp: {sec: 0, nanosec: 0}, frame_id: ''}, control: 2, save_map: true, map_name: '${MAP_NAME}'}"
```

### 4.3 原生地图切换、重定位与导航

切换到 HMI 中确认过的地图 ID：

```bash
ros2 service call /hal/map/switch_map \
  genie_msgs/srv/AGVSwitchMap \
  "{header: {stamp: {sec: 0, nanosec: 0}, frame_id: ''}, map_id: <MAP_ID>}"
```

查看定位结果：

```bash
ros2 topic echo /hal/position --once
```

`position_conf` 是原生定位置信度，`agv_pos_x`、`agv_pos_y` 的单位是米，`agv_angle` 单位是弧度。手动重定位时，机器人应静止，且坐标必须是地图坐标而非图片像素坐标：

```bash
ros2 service call /hal/loc/relocalize \
  genie_msgs/srv/ReLocalization \
  "{header: {stamp: {sec: 0, nanosec: 0}, frame_id: ''}, relocalization_mode: 1, x: <X>, y: <Y>, theta: <THETA>}"
```

原生导航前切到自动模式，再下发地图坐标目标：

```bash
ros2 service call /hal/switch_nav_mode \
  genie_msgs/srv/AGVModeControl \
  "{header: {stamp: {sec: 0, nanosec: 0}, frame_id: ''}, mode: 2}"

ros2 service call /hal/nav/navigate_to_pose \
  genie_msgs/srv/NavigatePose \
  "{header: {stamp: {sec: 0, nanosec: 0}, frame_id: ''}, x: <X>, y: <Y>, theta: <THETA>}"
```

## 5. 路线 C：迁移 ROS 2 Nav2

迁移 Nav2 不替换 G1 原生建图或重定位：G1 `.smap` 转换为 Nav2 地图；G1 原生位置发布为 `/odom`；前置激光通过 UDP 发布为 `/scan`；Nav2 的 `/cmd_vel` 经桥接发送到底盘。

### 5.1 生成 Nav2 地图

从原生系统导出 `.smap` 后，放在被 Git 忽略的目录中并转换：

```bash
cd <workspace>/g1-native-nav2-bridge
python3 scripts/generate_g1_smap_nav2_map.py \
  --smap robot_data/g1_vendor_map/f1.smap \
  --pgm robot_data/maps/map.pgm \
  --min-component-cells 6
```

然后使 `robot_data/maps/map.yaml` 的 `resolution` 和 `origin` 与脚本输出、`.smap` 头信息一致。

### 5.2 启动前检查

确认机器人已经在同一张 G1 原生地图内完成重定位，原生 Web/ROS 2 没有导航任务，急停可用，且上一次 Nav2 已退出。

本仓库只接收 UDP 激光。`deploy/g1-front-laser-forwarder.service` 是内置端激光转发的示例 service 文件；使用前必须按照实际网络修改 `ExecStart`、目标 IP 和转发程序路径。转发程序本身不随仓库发布。

### 5.3 启动、验证和设点

在机器人端运行：

```bash
cd <workspace>/g1-native-nav2-bridge
source scripts/ros_env.sh
./navigation.sh
```

启动后，在另一终端验证：

```bash
source scripts/ros_env.sh
ros2 topic echo /scan --once
ros2 topic echo /odom --once
ros2 run tf2_ros tf2_echo odom base_link
ros2 run tf2_ros tf2_echo map odom
```

无需 RViz，先生成带坐标轴、米制网格和图例的地图参考图：

```bash
cd <workspace>/g1-native-nav2-bridge
./map_coordinate_reference.sh
```

输出文件为 `robot_data/maps/map_coordinate_reference.svg`。当前地图外边界为 `X=[-4.190, 13.170) m`、`Y=[-4.332, 9.948) m`，尺寸为 `17.36 × 14.28 m`。外边界不是安全导航范围；应在参考图的围墙内部选择白色区域，并为机器人车体和障碍膨胀留出余量。地图更新后必须重新生成参考图。

使用 `./map_coordinate_reference.sh --check <X> <Y>` 时，脚本会先在机器人图形
桌面弹出参考图；查看后回到终端按 Enter，再输出坐标检查结果。无图形桌面时
使用 `--no-open`。

然后直接用地图坐标下发目标：

```bash
cd <workspace>/g1-native-nav2-bridge
./navigate_to_pose.sh <x米> <y米> [朝向角度]
```

例如：

```bash
./navigate_to_pose.sh 1.20 -0.50 90
```

`x`、`y` 是 `map` 坐标系中的米制坐标，不是地图像素；朝向使用角度制并默认为 `0°`，其中 `0°` 指向地图 `+X`、`90°` 指向地图 `+Y`。脚本会打印地图范围，拒绝越界或位于静态障碍上的坐标，持续报告剩余距离；按 `Ctrl-C` 会取消目标。静态检查不能代替 Nav2 的 footprint、膨胀层、实时障碍与路径连通性判断。首次测试只选择前方空旷处 `0.5–1.0 m` 的短目标。

如需可视化诊断，也可运行 RViz：

```bash
source scripts/ros_env.sh
rviz2 -d robot_xj_project.rviz
```

固定坐标系选择 `map`。确认 `Map`、`TF`、`RobotModel`、`LaserScan`、局部代价地图均正常后，可用 **Nav2 Goal** 发送短距离目标。不要使用 `2D Pose Estimate`，位置不对时应停止 Nav2 后回到 G1 原生系统重定位。

### 5.4 停止与切回原生系统

1. 等待坐标导航结束，或在 `navigate_to_pose.sh` 终端按 `Ctrl-C` 取消目标并等待机器人停止。
2. 在 `navigation.sh` 终端按 `Ctrl-C`，关闭 RViz（若已打开），停止激光转发服务。
3. 加载环境后切回原生自动模式：

```bash
source scripts/ros_env.sh
ros2 service call /hal/switch_nav_mode \
  genie_msgs/srv/AGVModeControl \
  "{header: {stamp: {sec: 0, nanosec: 0}, frame_id: ''}, mode: 2}"
```

如果原生界面仍不能控制底盘，先确认机器人静止，必要时重启 G1 并先验证原生手动控制。

## 6. 快速排障

| 现象 | 优先检查 |
| --- | --- |
| `robot_navigation` 找不到 | 重新 `./scripts/build.sh` 并 `source scripts/ros_env.sh`。 |
| `/scan` 无数据 | 激光转发程序、UDP 端口 `45557`、网络和 `laser` TF。 |
| 地图或激光错位 | 停止 Nav2，在原生系统重新定位；核对 `.smap` 与 `map.yaml` 的分辨率、原点。 |
| G1 Web 无法控制底盘 | Nav2 可能遗留在 `mode=1`；停止 Nav2 后切回 `mode=2`，必要时重启。 |
| 避障不理想 | 在 RViz 检查 `/scan`、局部代价地图、速度限制、footprint 和后方盲区。 |
