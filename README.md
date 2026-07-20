# G1 原生地图到 Nav2 桥接

这个仓库把智元 G1 的**原生建图、原生定位与前置激光**接入 ROS 2 Nav2。它不包含 G1 厂商 GDK，也不替代 G1 的 SLAM。

## 工作边界

```text
G1 原生 Web / GDK 建图 → .smap 地图
                         ↓
      generate_g1_smap_nav2_map.py → map.pgm + map.yaml
                         ↓
G1 原生定位 + 前置激光 + 底盘接口 → ROS 2 Nav2
```

- 建图、地图切换和重定位：G1 原生系统完成。
- 本仓库：导出 Nav2 地图、桥接 `/odom`、`/scan` 与 `/cmd_vel`，并启动 Nav2。
- 不使用 Livox、FAST-LIO、PCD 建图或 AMCL。

## 前置条件

- G1 已安装并运行与机器人固件匹配的厂商 GDK/运行时（通常为 `/home/agi/app`）。
- 原生 `robot-service` 已运行，能提供 G1 SDK 或 `/hal/...` 接口。
- Ubuntu 22.04 与 ROS 2 Humble；已安装 `nav2_bringup`、`robot_state_publisher`、`rviz2`。

不要把厂商 GDK、G1 地图、标定数据或 GDK 使用指南 PDF 提交到此仓库。它们的获取与再分发应遵循厂商许可。

## 安装与构建

```bash
./env_install.sh --yes
./scripts/build.sh
./scripts/check_env.sh
```

`env_install.sh` 会以 `sudo` 安装 ROS 依赖；请先审阅。更多原生建图、导图和安全要求见 [G1 原生建图与 Nav2](docs/G1_NATIVE_MAPPING_AND_NAV2.md)。

## 常用命令

```bash
# 通过 G1 原生系统完成建图并获得 f1.smap 后，导出 Nav2 栅格地图
python3 scripts/generate_g1_smap_nav2_map.py \
  --smap robot_data/g1_vendor_map/f1.smap \
  --pgm robot_data/maps/map.pgm

# 确认 G1 已在正确地图上完成原生重定位后，启动 Nav2
./navigation.sh
```

`navigation.sh` 会将 G1 切换到 `mode=1` 手动模式，让 Nav2 的 `/cmd_vel` 经 G1 SDK 发送到底盘。首次测试必须在空旷区域低速进行，并确保急停可用。

## 不随仓库提交的文件

- G1 GDK/厂商运行时与 `a2d_sdk`、`genie_msgs`
- `.smap`、`.bmap`、`map.pgm`、地图截图、日志与 bag
- `build/`、`install/`、`log/`

仓库没有统一许可证；请在公开前确认自己的代码和引用的第三方组件均有合适的再分发许可。
