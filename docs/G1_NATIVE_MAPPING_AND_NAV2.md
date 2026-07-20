# G1 原生建图与 Nav2 使用说明

本项目使用 G1 原生 SLAM；请不要同时启动原生导航与 Nav2，也不要让两个定位器同时发布同一条 TF 链。

## 1. 验证原生接口

在 G1 上加载本项目环境后，确认厂商运行时正常：

```bash
source scripts/ros_env.sh
ros2 service list | grep -E \
"/hal/switch_nav_mode|/hal/slam/mapping_control|/hal/map/switch_map|/hal/loc/relocalize"
ros2 topic list | grep -E "/hal/position|/hal/map"
```

若接口不存在，先由 G1 原生系统恢复或启动与当前固件匹配的 `robot-service`。不要从其他机器复制 GDK 二进制来替代厂商安装。

## 2. 原生建图

在空旷区域、急停可用的情况下：

1. 在 G1 Web HMI 中切换到手动模式，创建并开始扫描地图；或通过 GDK 调用 `/hal/slam/mapping_control`。
2. 低速手动驾驶，形成小闭环后再扩展范围；完成后停止并保存地图。
3. 确认机器人已上传/保存原生 `.smap` 地图，并能在该地图内完成原生重定位。

不要在 Web 已开始扫图时重复调用 `mapping_control`，也不要在原生导航运行时启动 Nav2。

## 3. 生成 Nav2 地图

将 `.smap` 从 G1 导出到本机的临时目录（不要提交），然后运行：

```bash
python3 scripts/generate_g1_smap_nav2_map.py \
  --smap robot_data/g1_vendor_map/f1.smap \
  --pgm robot_data/maps/map.pgm \
  --min-component-cells 6
```

检查 `robot_data/maps/map.yaml` 的分辨率和原点与 `.smap` 头信息一致。`map.pgm` 和 `.smap` 是场地数据，均已被 `.gitignore` 排除。

## 4. 启动 Nav2

先在 G1 原生系统中切换到目标地图并完成重定位，确认位置置信度正常。确认原生 Web/GDK 没有下发导航任务后：

```bash
./navigation.sh
```

数据流为：G1 SDK 位置 → `/odom`，G1 前置激光 UDP → `/scan`，Nav2 `/cmd_vel` → G1 SDK 底盘速度接口。先只发送 0.5–1 m 的短目标验证速度方向与急停，再逐步扩大范围。
