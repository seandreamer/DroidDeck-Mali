# 玄戒 O3 上的 P5R 性能验证

基线为 seandreamer/DroidDeck-Mali 的 DroidDeck-mali-experimental 分支，提交 eec690d。用户报告约 40 FPS、偶发 10 FPS，尚未复测。对应的帧时间分别是 25 ms 和 100 ms。第一轮先观察长帧，再选择清晰度。

## 已核对的设备信息

小米平板 9 Pro Max（yingtian），Android API 37，系统 Vulkan 返回 Mali-G2-Ultra-NX MC16。屏幕横向 3408×2272，查询时 120 Hz。CPU 0–3、4–7、8–9 的最高频率分别约为 3.15、3.69、4.36 GHz。系统可见总内存约 15 GiB。普通 ADB shell 无权读取 gpufreq_core 和 gpufreq_top 的当前频率。

Android Vulkan 名称仅供识别。进入 Steam 界面不能说明 P5R 用了哪个 Vulkan 后端。先记下 APK、rootfs 和驱动包版本，核对会话日志的 size、fps、gpu safety、ICD 和 P5R 的 DXVK 设备名。若出现 llvmpipe 或 lavapipe，先查软件渲染路径。保留原有 GPU 安全开关，不自动启用实验驱动。

## 优先查清启动路径

基线的 tools/linuxfs/overlay/usr/local/bin/droiddeck-session 在外层 Mali 硬件会话调用 droiddeck-mali-check。若装有 vulkaninfo 和 timeout，探测成功后还要求摘要含 Mali-G615，否则以 78 退出。Android 端识别 O3 不会改变此检查。已能进入 Steam 的安装需对照实际 rootfs、日志中 DD_MALI_GPU_REPORTED、DD_MALI_PROBE_SKIPPED、DD_MALI_WRONG_GPU 以及软件模式标记。不能从启动成功推断驱动适配，也不应仅放宽字符串检查。

## feature/xring-o3 的改动

Android 端仅在设备代号为 yingtian 且 SOC_MODEL 为 O3 时显示「性能 → 玄戒 O3 实验选项」。两个开关默认关闭，仅作用于硬件加速的 Steam 模式，重启会话生效。关闭两个开关即可恢复原调度和显示设置。

1. 先保持两个开关关闭，建立基准。
2. 单独打开「限制 Steam 网页进程」。在可见 10 核且未手动指定客户端核心时，尝试把 steamwebhelper 限制到 0–3。此选项不绑定游戏和 Gamescope。若菜单卡顿或游戏长帧增加，关闭。
3. 关闭上一项，单独打开「独立游戏显示」。会话设为 900p，在 Steam 游戏属性里尝试 720p，确认游戏内实际尺寸。该选项启用两个 Xwayland 服务，可能增加内存占用或触发 800×600 回退。手动 BL_XWAYLAND_COUNT 优先。

O3 硬件模式的探测与以上两个开关独立。若能运行 vulkaninfo，要求 deviceName 字段匹配 Mali-G2-Ultra-NX，只有 driverName 匹配不算通过。若 PanVK 报告不同别名，会拒绝启动并记录 DD_MALI_WRONG_GPU。缺少 vulkaninfo 或 timeout 时仍按原逻辑记录跳过。没有修改 PanVK 二进制、开启默认硬件加速或更改系统频率。

## 对照测试

固定同一存档、镜头路线、亮度、供电和画质，关闭插帧和动态分辨率（如有），记录限帧和垂直同步设置。每组重启会话，先跑一次预热，再测同一路线 60 秒两次。记录首次和重复经过同一区域的差异。最后用首组再跑一次，检查热积累。

| 会话分辨率 | 像素数相对 720p | 用途 |
|---|---:|---|
| 1280×720 | 1.00 | 基准 |
| 1600×900 | 1.56 | 清晰度候选 |
| 960×540（自定义，若游戏支持） | 0.56 | 判断对像素量的敏感度 |

在 DroidDeck 中设会话尺寸，再核对游戏实际分辨率。默认单 Xwayland 时 Steam 单游戏分辨率可能无效。保留 16:9 比例，3:2 面板上下有黑边是正常的。原生全屏像素量是 720p 的 8.4 倍，且比例不同。

* 降低分辨率明显改善帧时间，优先评估渲染和合成负载。若 900p 仍有余量，再试 1080p。
* 低分辨率仍在同处卡顿，比较冷、热缓存，检查着色器编译、转译、资源读取和内存压力。只凭 CPU 频率不能判定瓶颈。
* 若持续运行后恶化，对齐热状态和帧时间。120 Hz 下另测 30 FPS 上限的稳定性，确认实际刷新率和游戏帧时间。Gamescope 的 -r 只说明对外公布的刷新率。

## 在电脑上采样

将 Android SDK 的 platform-tools 加入 PATH，在仓库根目录运行。游戏运行时从第一条命令选出实际呈现画面的 SurfaceView 完整名称。

```powershell
python tools/o3_trace.py -s SERIAL --list
python tools/o3_trace.py -s SERIAL --seconds 60 --layer '完整图层名' > run720.csv
```

不传 --layer 时只采系统数据。每秒记录三组 CPU 瞬时频率、可用内存、Android 热状态，以及可选的图层呈现间隔统计。空值表示缺数据，history_gap=1 表示时间戳历史可能丢失。p95_ms 是每个采样窗口的第 95 百分位。Android 合成层可能重复显示同一游戏帧，必须与游戏内帧时间对照。脚本无需 root，不改设备配置。
