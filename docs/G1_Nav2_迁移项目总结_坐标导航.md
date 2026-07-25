# G1 机器人 Nav2 导航与动态避障迁移项目总结

> 项目状态：导航、实时前激光、地图显示、局部/全局代价地图和底盘速度控制链路已联调通过。
>
> 最后更新：2026-07-24
> 目标：将原小车使用的 ROS 2 Nav2 导航框架，迁移至智元 G1 机器人；复用 G1 原生建图与定位能力，并实现坐标设点导航和激光动态避障。

---

## 1. 项目背景与目标

G1 自带系统已经具备建图、重定位、底盘驱动与前置激光感知能力，但其导航算法和通信链路是厂商封装的。原项目的小车则基于 ROS 2 Nav2，能够在 RViz 中加载地图、设置导航目标、生成路径并通过代价地图避障。

本次迁移的核心不是重新开发 SLAM，而是将 G1 已经可靠运行的能力接入 Nav2：

1. 保存并导出 G1 原生地图。
2. 将 G1 原生地图转换成 Nav2 可加载的 `map.pgm + map.yaml`。
3. 将 G1 前置激光转换为 ROS 2 `sensor_msgs/LaserScan`，发布到 `/scan`。
4. 将 G1 原生定位接入 ROS TF 与 `/odom`。
5. 让 Nav2 的 `/cmd_vel` 通过 G1 官方 DDS 通道真正驱动底盘。
6. 配置局部与全局代价地图，使动态障碍能影响局部绕障和全局重规划。
7. 支持命令行输入 `map` 坐标导航；RViz 仅作为可选诊断工具。

本项目**不使用 Livox**。G1 已有可用于定位和动态避障的前置激光，Livox 驱动启动失败的根因是设备不在该网络接口/未连接，而不是 Nav2 的必要依赖。

---

## 2. 最终系统架构

```mermaid
flowchart LR
    A["G1 原生前置激光\n811 点 / 帧"] --> B["内置计算单元\nUDP Forwarder"]
    B -->|"UDP 45557 / G1LS"| C["ROS 2 LaserScan 节点\n/scan"]
    C --> D["Nav2 Local Costmap\n实时避障"]
    C --> E["Nav2 Global Costmap\n动态重规划"]

    F["G1 原生定位\n/hal/position / SDK"] --> G["位置桥接\n/odom + odom->base_link"]
    H["导出的静态地图\nmap.pgm + map.yaml"] --> I["map_server"]
    I --> J["map->odom"]
    J --> G

    D --> K["Nav2 Controller / Planner"]
    E --> K
    K -->|"/cmd_vel"| L["Cosine DDS 底盘桥接"]
    L -->|"RobotDds.move_wheel"| M["G1 底盘"]
    N["RViz（机器人本机）"] --> I
    N --> D
    N --> E
    N --> K
```

### TF 关系

```text
map -> odom -> base_link -> laser
```

- `map -> odom`：导出地图坐标与 G1 原生定位坐标的固定对齐关系。
- `odom -> base_link`：由 G1 原生定位 SDK 持续发布。
- `base_link -> laser`：由机器人 URDF 发布。

这种划分保留了 G1 原生重定位的稳定性，Nav2 只使用其位姿结果，不再重复运行 AMCL。

---

## 3. 地图备份与转换

### 3.1 原生地图备份

通过本地电脑（macOS、Linux 或 Windows OpenSSH）经由跳板机复制机器人文件。
先把实际 G1 地址写入环境变量：

```bash
export G1_IP=YOUR_G1_IP
scp -J agi@"$G1_IP" \
  neardi@10.42.0.153:/home/neardi/workspace/g1_map_backup_20260714.tar.gz \
  <本地保存目录>/
```

示例本地保存目录：macOS/Linux 可使用 `~/Documents/robots_surf/`；Windows PowerShell 可使用 `C:/Users/<用户名>/Documents/robots_surf/`。

地图源文件为 G1 原生 `.smap` 格式，例如 `/home/neardi/workspace/f1.smap`。该格式由厂商系统使用，不能直接被 Nav2 的 `map_server` 加载。

### 3.2 Nav2 地图产物

生成的导航地图保存在项目的 `robot_data/maps/` 中：

```text
robot_data/maps/
├── map.pgm       # Nav2 栅格地图
└── map.yaml      # 分辨率、原点、阈值等地图元数据
```

`map.yaml` 中记录了地图分辨率 `0.02 m/cell`、原点和占据阈值。运行日志确认地图尺寸为 `868 x 714`，能够被 `map_server` 正常加载。

### 3.3 地图噪点处理策略

原始 G1 地图中存在少量孤立浅色噪点。此前若过度滤波会误删真实障碍，因此采用保守规则：

```python
# 示意：仅删除非常小的孤立连通域，保留墙体、家具和主要障碍区域。
if connected_component_area <= 5:
    clear_component(component)
```

该策略只处理极小的离散噪声，不改变墙体轮廓、障碍区域或路径结构。静态地图的清理与实时动态障碍分开处理，避免把激光实际观察到的障碍错误删除。

---

## 4. 前置激光接入与问题修复

### 4.1 为什么没有使用 Livox

曾尝试启动 `livox_ros_driver2`，日志显示：

```text
bind failed
Failed to init livox lidar sdk.
Init lds lidar fail!
```

这说明当前 G1 上没有可被该驱动绑定的 Livox 设备或网络接口。后续确认 G1 原生系统自身已经有用于导航的前置激光，因此改用原生数据链路。

### 4.2 激光数据转发

G1 内置计算单元运行系统级服务：

```text
g1-front-laser-forwarder.service
```

它将原生前置激光转发到机器人主机：

```text
目标地址：10.42.0.101:45557
数据格式：G1LS UDP
扫描数量：811 points/frame
```

服务状态验证示例：

```text
Active: active (running)
forwarded ... scans, last_points=811
```

### 4.3 UDP 到 ROS `LaserScan` 的转换

新增节点：[g1_front_laser_udp_scan_node](<robot_xj_project on G1/src/robot_navigation/scripts/g1_front_laser_udp_scan_node>)。

关键设计：

- 监听 UDP `45557` 端口。
- 校验 `G1LS` 魔数与报文长度。
- 将毫米距离转换为米。
- 将 G1 的 `50000 mm` 无回波值转换成 `math.inf`。
- 发布 `/scan`，坐标系为 `laser`。
- 根据真实扫描范围设置为 `-135° ~ +135°`，即 `270°`。

核心代码如下：

```python
sequence, stamp_sec, count = struct.unpack("!IdH", data[4:18])
values = struct.unpack("!" + "H" * count, data[18:18 + count * 2])

msg = LaserScan()
msg.header.frame_id = "laser"
msg.angle_min = -2.35619449
msg.angle_max = 2.35619449
msg.angle_increment = (msg.angle_max - msg.angle_min) / (count - 1)

for value in values:
    distance = value / 1000.0
    msg.ranges.append(
        distance if 0.15 <= distance < 50.0 and value != 50000 else math.inf
    )

publisher.publish(msg)
```

### 4.4 激光异常的根因与修复

初期 RViz 中激光点呈放射状、地图与激光明显不重合。排查发现原生激光报文中并非所有数组段都是独立角度扫描；实际 `811` 个距离点由正确的两个距离段构成，其余字段是伴随数据。错误拼接会导致角度与距离一一对应关系被破坏，从而出现“乱射线”。

修复后：

- 每帧固定发布 `811` 点。
- 扫描角度与 G1 自带界面一致。
- RViz 中激光与地图边界能够对齐。

---

## 5. 定位、重定位与 TF 迁移

### 5.1 迁移思路

G1 自带系统已经具备重定位能力和位置置信度，因此不再在 Nav2 中引入第二套 AMCL。这样可避免两个定位器竞争 `map -> odom` 变换，导致地图抖动、激光错位或重复定位。

Nav2 使用的位姿由 G1 SDK 获取，并转换为 ROS 里程计和 TF：

```text
G1 SDK position -> /odom -> odom -> base_link
```

启动文件中的位置桥接配置：

```python
g1_position_to_odom_node = Node(
    package='robot_navigation',
    executable='g1_position_to_odom_node',
    parameters=[{
        'position_source': 'sdk',
        'pose_fields': 'agv',
        'sdk_poll_rate_hz': 20.0,
        'odom_topic': '/odom',
        'odom_frame': 'odom',
        'base_frame': 'base_link',
        'publish_tf': True,
    }])
```

### 5.2 重定位流程

正常运行时先在 G1 自带系统完成重定位，确认位置置信度恢复正常，再启动 Nav2。Nav2 启动后不需要再次使用 RViz 的 `2D Pose Estimate`。

只有当以下现象出现时，才需要停止导航并重新使用 G1 原生系统重定位：

- 激光与静态地图整体平移或旋转错位。
- G1 原生位置置信度明显下降。
- 机器人不在已建图区域或地图本身发生变化。

---

## 6. 底盘控制迁移：关键问题与最终方案

### 6.1 初始问题

初始方案将 Nav2 的 `/cmd_vel` 转发到 ROS 话题 `/mbc/wheel_command`。虽然在 ROS 中能观察到速度消息，但机器人不移动。

这说明“ROS 话题可见”不等于“底盘执行”。根据 GDK 及实机验证，G1 的轮速命令需要通过厂商 Cosine DDS 通道下发。

### 6.2 分层验证方法

先避开 Nav2，直接使用 GDK 的 `RobotDds.move_wheel()` 做低速短距离测试：

```python
from a2d_sdk.robot import RobotDds

robot = RobotDds(wheel_cmd_topic='/mbc/wheel_command')
robot.move_wheel(0.05, 0.0)
```

实测机器人移动约 `2.24 cm`。这证明：

1. G1 底盘、驱动器与安全状态可以接受官方 DDS 指令。
2. 速度单位为 `m/s`。
3. 原先的问题不在底盘硬件，而在 ROS 到厂商通信层。

之后再通过新的 `/cmd_vel` 桥接测试，实测移动约 `1.89 cm`，验证了完整链路。

### 6.3 新的 Cosine DDS 桥接

新增文件：[g1_cmd_vel_cosine_bridge](<robot_xj_project on G1/src/robot_navigation/scripts/g1_cmd_vel_cosine_bridge>)。

桥接职责：

```text
Nav2 /cmd_vel (geometry_msgs/Twist)
        -> 限幅与超时保护
        -> RobotDds.move_wheel(vx, wz)
        -> G1 Cosine DDS
        -> G1 底盘
```

核心代码：

```python
class G1CmdVelCosineBridge(Node):
    def __init__(self):
        self.max_linear_x = 0.20
        self.max_angular_z = 0.20
        self.command_timeout_sec = 0.25
        self.robot = RobotDds(wheel_cmd_topic='/mbc/wheel_command')
        self.create_subscription(Twist, '/cmd_vel', self.command_callback, 10)
        self.create_timer(1.0 / 20.0, self.publish_command)

    def publish_command(self):
        if command_is_fresh(self.command_timeout_sec):
            vx = clamp(self.last_command.linear.x, self.max_linear_x)
            wz = clamp(self.last_command.angular.z, self.max_angular_z)
        else:
            vx, wz = 0.0, 0.0
        self.robot.move_wheel(vx, wz)
```

安全措施：

- 线速度与角速度均限幅为 `0.20`。
- `0.25 s` 未收到新指令时自动发送零速度。
- 节点退出前连续发送 5 次零速度。
- 厂商 SDK 的 DDS 工作线程不会自动退出，因此最后显式结束进程，防止退出时遗留后台线程。

---

## 7. Nav2 启动编排

主启动文件：[g1_navigation.launch.py](<robot_xj_project on G1/src/robot_navigation/launch/g1_navigation.launch.py>)。

它统一启动：

1. `robot_state_publisher`：发布 URDF 中的机器人与激光外参。
2. G1 导航模式切换：切到手动模式，使外部 Nav2 可以控制轮速。
3. `g1_position_to_odom_node`：读取 G1 SDK 定位并发布 `/odom`。
4. `static_transform_publisher`：发布 `map -> odom`。
5. `g1_front_laser_udp_scan_node`：发布 `/scan`。
6. `g1_cmd_vel_cosine_bridge`：将 `/cmd_vel` 送入 G1 底盘。
7. `nav2_bringup`：启动地图、规划、控制、行为树和代价地图。

关键启动配置：

```python
g1_front_laser_scan_node = Node(
    package='robot_navigation',
    executable='g1_front_laser_udp_scan_node',
    parameters=[{
        'listen_port': 45557,
        'scan_topic': '/scan',
        'frame_id': 'laser',
        'angle_min': -2.35619449,
        'angle_max': 2.35619449,
    }])

g1_cmd_vel_bridge_node = Node(
    package='robot_navigation',
    executable='g1_cmd_vel_cosine_bridge',
    parameters=[{
        'input_topic': '/cmd_vel',
        'output_topic': '/mbc/wheel_command',
        'max_linear_x': 0.20,
        'max_angular_z': 0.20,
    }])
```

---

## 8. 动态避障配置与优化

### 8.1 发现的问题

首次导航时，动态避障效果偏弱。配置排查发现：

- `obstacle_min_range: 0.35`：`0.35 m` 内的障碍会被忽略。
- 仅局部代价地图有 `obstacle_layer`：全局路径不会为新出现的障碍重新规划。
- 局部膨胀半径只有 `0.45 m`，足迹 padding 为 `0.05 m`，安全边界偏小。
- 控制器目标频率为 `30 Hz`，日志持续报告 `Control loop missed its desired rate`，造成避障决策延迟。

### 8.2 修正原则

目标不是把所有区域都膨胀成不可通行，而是在保留主要可通行空间的前提下，使机器人更早看见障碍、更愿意绕开障碍，并保证控制器实时性。

### 8.3 最终参数

修改文件：[navigation.yaml](<robot_xj_project on G1/src/robot_navigation/config/navigation.yaml>)。

```yaml
controller_server:
  ros__parameters:
    controller_frequency: 10.0

    FollowPath:
      max_vel_x: 0.20
      max_vel_theta: 0.20
      max_speed_xy: 0.20
      acc_lim_x: 0.5
      decel_lim_x: -0.8
      BaseObstacle.scale: 0.2

local_costmap:
  local_costmap:
    ros__parameters:
      footprint_padding: 0.10
      inflation_layer:
        inflation_radius: 0.60
        cost_scaling_factor: 3.0
      obstacle_layer:
        observation_sources: scan
        scan:
          topic: /scan
          clearing: true
          marking: true
          obstacle_min_range: 0.15
          obstacle_max_range: 6.0
          raytrace_min_range: 0.15
          raytrace_max_range: 6.0
```

全局代价地图同步加入动态障碍层：

```yaml
global_costmap:
  global_costmap:
    ros__parameters:
      plugins: ["static_layer", "obstacle_layer", "inflation_layer"]
      obstacle_layer:
        plugin: "nav2_costmap_2d::ObstacleLayer"
        observation_sources: scan
        scan:
          topic: /scan
          clearing: true
          marking: true
          obstacle_min_range: 0.15
          obstacle_max_range: 6.0
```

运行日志已验证：

```text
local_costmap ... Using plugin "obstacle_layer"
local_costmap ... Subscribed to Topics: scan
global_costmap ... Using plugin "obstacle_layer"
global_costmap ... Subscribed to Topics: scan
Publishing first scan: ..., points=811
Managed nodes are active
```

---

## 9. 坐标导航与可选 RViz 诊断

保持 `navigation.sh` 运行，在第二个终端直接输入 `map` 坐标：

```bash
cd /home/agi/robot_xj_project_g1_map_nav_20260714
./navigate_to_pose.sh <x米> <y米> [朝向角度]
```

例如，导航到 `(1.20, -0.50)` 并以 `90°` 朝向结束：

```bash
./navigate_to_pose.sh 1.20 -0.50 90
```

设点前可运行 `./map_coordinate_reference.sh`，生成 `robot_data/maps/map_coordinate_reference.svg`。该图叠加米制 X/Y 网格、零坐标轴、地图范围和障碍图例；当前地图范围为 `X=[-4.190, 13.170) m`、`Y=[-4.332, 9.948) m`。此范围只是栅格外边界，目标仍应位于围墙内部并保留安全余量。

朝向使用角度制：`0°` 指向地图 `+X`，`90°` 指向地图 `+Y`。脚本通过 Nav2 标准 `/navigate_to_pose` action 下发目标，持续输出剩余距离，并等待成功、取消或失败结果；按 `Ctrl-C` 会主动取消当前目标。它只替代 RViz 的设点操作，不会绕过路径规划、代价地图、动态避障或底盘速度限幅。

如需观察地图、激光和代价地图，仍可选用 RViz。

RViz 运行在 G1 机器人本机图形桌面，而非从 macOS、Windows 或 Linux 本地电脑进行 X11 转发。这样避免 XQuartz、VcXsrv 等 X11 环境的 OpenGL 间接渲染和 `Unable to create rendering window` 问题。

```bash
cd /home/agi/robot_xj_project_g1_map_nav_20260714
source scripts/ros_env.sh

# 启动导航
./navigation.sh

# 另开一个终端，在机器人本机启动 RViz
DISPLAY=:0 XAUTHORITY=/home/agi/.Xauthority \
rviz2 -d install/nav2_bringup/share/nav2_bringup/rviz/nav2_default_view.rviz
```

RViz 测试步骤：

1. 确认地图、机器人模型、TF、局部/全局代价地图均无 `Error`。
2. 确认 `LaserScan` 与墙体/障碍对齐。
3. 在 G1 自带系统中确认定位置信度正常。
4. 使用 `Nav2 Goal`，先设置 `0.5–1 m` 的短距离目标。
5. 将静态障碍物放在前方安全距离外，观察局部代价地图是否标记、路径是否绕行或停止。
6. 逐步扩展距离和复杂度，记录绕障成功率、最小间距与重规划表现。

---

## 10. 主要问题、定位过程与解决结果

| 问题 | 原因 | 解决方案 | 结果 |
|---|---|---|---|
| `robot_navigation` 找不到 | 工作区未构建/未 source，或包路径不是当前工程 | 统一使用 `scripts/ros_env.sh` 与部署后的 `install/` 路径 | 可正常启动项目包 |
| Livox 驱动 `bind failed` | 当前硬件不具备可绑定的 Livox 数据源 | 改用 G1 原生前置激光 | 不依赖 Livox |
| 激光在 RViz 中呈放射状 | 原生报文数组解析错误，角度与距离错配 | 按真实 811 点距离段解析并生成 `LaserScan` | 激光与地图对齐 |
| 地图与激光不重合 | 原生坐标、导出地图坐标与 TF 未统一 | 构建 `map -> odom -> base_link -> laser`，保留 G1 原生定位 | 地图显示稳定 |
| ROS 有 `/cmd_vel` 但底盘不动 | ROS 话题不等于厂商底盘执行通道 | 改用 GDK `RobotDds.move_wheel()` | 完整链路实测移动约 1.89 cm |
| 代价地图过大、噪点多 | 原图噪声与过强膨胀混杂 | 静态地图保守滤波；局部动态代价图独立配置 | 保留主要障碍与可通行区 |
| 避障不够积极 | 近距离障碍被忽略，全局无动态障碍层，控制频率过高 | 降低最小检测距离、增加全局障碍层、增大安全边界、降频 | 新配置已加载，待现场场景统计验证 |
| 本地电脑无法运行 RViz | SSH/X11/OpenGL 图形环境限制 | 在 G1 本机 `:0` 显示器运行 | RViz 成功打开 |

---

## 11. 已验证结果

### 已完成并验证

- G1 原生地图已备份到本地，并导出为 Nav2 地图格式。
- 地图可以被 `map_server` 加载。
- G1 前置激光通过 UDP 转发，ROS 侧稳定得到 `811` 点/帧 `/scan`。
- G1 原生定位能够转换为 `/odom` 与 `odom -> base_link`。
- TF 架构、地图、机器人模型和激光可在 RViz 中显示。
- 官方 GDK 直控底盘低速移动约 `2.24 cm`。
- Nav2 `/cmd_vel -> Cosine DDS -> 底盘` 低速移动约 `1.89 cm`。
- Nav2 已启动局部及全局动态障碍层，均已订阅 `/scan`。
- RViz 已可在机器人本机运行。
- 坐标导航客户端已完成静态检查和模拟 action 成功链路测试，待在 G1 实机进行运动验收。

### 需要继续做现场量化测试

- 不同距离、不同材质障碍物的最小有效识别距离。
- 机器人在路径上遇到动态障碍时的停止距离、绕行成功率和重规划时间。
- 狭窄通道内 `0.60 m` 膨胀半径是否过于保守，需要基于真实车体宽度和场地宽度再微调。
- 连续运行时 CPU 占用、控制循环频率和网络延迟。

---

## 12. 安全边界与当前限制

1. **前置激光仅覆盖约 270°。** 机器人后方存在感知盲区，不应依赖 Nav2 在后退时进行完全自动避障。
2. **G1 原生“触边”保护仍保持开启。** 它是物理防撞/急停输入，当前没有关闭。若需关闭，应仅在机器人架空或完全隔离的测试环境中进行，并保留恢复方案。
3. **Nav2 速度已限制为 `0.20 m/s`。** 这是当前用于首次现场测试的安全速度，不代表系统最终性能上限。
4. **动态避障不能替代现场安全员。** 首次测试应使用短距离目标、低速、空旷区域，并预留人工急停措施。

---

## 13. 总结

本次工作完成了 G1 原生导航能力与 ROS 2 Nav2 的跨系统迁移。项目没有重复开发定位和建图，而是保留 G1 已验证的原生地图、重定位和前置激光能力，在 ROS 侧构建统一的 TF、`/scan`、`/odom` 与 `/cmd_vel` 接口。

关键技术突破包括：

1. 解析并转发 G1 原生激光为标准 ROS `LaserScan`，修复了早期扫描字段解析错误导致的激光放射状异常。
2. 通过 GDK 确认 G1 底盘不执行普通 ROS 话题转发，而需使用 Cosine DDS；据此实现了 Nav2 `/cmd_vel` 到 `RobotDds.move_wheel()` 的安全桥接。
3. 将 G1 原生定位接入 `map -> odom -> base_link` 坐标链，避免重复定位器造成地图与激光错位。
4. 重新设计局部和全局代价地图，使实时激光障碍既能触发近距离避障，也能参与全局路径重规划。

最终系统已具备通过命令行输入地图坐标、生成路径并控制底盘运动的完整链路；RViz 保留用于显示 G1 地图、实时激光和代价地图。坐标客户端的软件链路已验证，下一步需在 G1 实机用前方 `0.5–1.0 m` 的短目标完成运动验收。后续工作将集中于真实场地的动态障碍量化测试、狭窄通道参数微调，以及后方盲区的安全感知补充。
