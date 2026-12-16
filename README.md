# DroidDeck-Mali 玄戒 O3 适配进度

更新于 2026-12-15 · 本地分支 `feature/xring-o3` · [原始基线 eec690d](https://github.com/seandreamer/DroidDeck-Mali/tree/eec690d5240af4a3bccc5db87f887007bf838749)

**当前阶段：已构建 Linux ARM64 驱动包，离线加载通过；配套 APK 也已通过 CI 构建并发布（[xring-o3-latest](https://github.com/seandreamer/DroidDeck-Mali/releases/tag/xring-o3-latest)）。下一步是验证实际 GPU 枚举和画面输出。** 平板工作期间不连接 ADB，不改系统设置，不占用 DP-in。

## 目标和判断依据

设备是小米平板 9 Pro Max（yingtian），玄戒 O3，Android Vulkan 曾报告 `Mali-G2-Ultra-NX MC16`。用户反馈《女神异闻录 5 皇家版》（P5R）约 40 FPS，偶尔降到 10 FPS，相当于帧时间从约 25 ms 拉长到 100 ms。旧安装已删除，原驱动版本、渲染路径和实际分辨率待核实。

先减少长帧，再提升画面清晰度。以 1280×720 为基准，单独测试 1600×900。记录帧时间第 95 百分位、超过 50 ms 的帧数和游戏实际分辨率。尚无新版实机帧率数据。

| 选择 | 理由 | 需要验证 |
| --- | --- | --- |
| 优先移植 [O3 版 PanVK](https://github.com/freefrank/mali-g2-panvk/tree/1dad5deafa5d3811c2682ae8fc7e1b782e708f68/driver) | 已有 G2 架构和 kbase 后端，能在 Linux 容器中尝试直接访问 GPU | 内核接口、内存共享、同步和实际渲染 |
| 先打通 Wayland | Gamescope 需要把画面交给 Android 侧合成器 | 当前包没有原生 X11 WSI，部分客户端可能无法启动。未证明零拷贝 |
| 保留 MaliBridge 作为对照 | 原厂驱动优化可能抵消桥接的通信成本 | 同机同场景测试前，不能判断哪条路径更快 |
| 两项性能实验默认关闭 | 分别隔离 Steam 后台负载和单游戏分辨率问题 | 每轮只开一项，确认有收益再保留 |

## 任务清单

- [x] 从用户的 fork 建独立分支，保留原有 G615 分支。
- [x] 修复 Android 端 GPU 名称识别，增加 [只读采样工具](tools/o3_trace.py)。两个 Java 测试和七个 Python 测试通过（X11 WSI 探针测试随 alpha2 补上）。
- [x] 新增 O3 的 Linux GPU 探测分支及中英文性能选项。可单独限制 Steam 网页进程到 CPU 0–3，或启用两个 Xwayland 服务。保留软件模式和手动设置优先级。
- [x] 在 WSL Ubuntu 中构建宿主机着色器工具、ARM64 无显示版和 Wayland 版 PanVK。补全 Mesa Wayland 加载代码和 Vulkan 头文件。
- [x] 从原驱动包的 MIT 适配器源码重新编译 O3 版本，打包并校验 ELF 架构、glibc 依赖和 ZIP 完整性。
- [x] 在 QEMU 中分别加载后端和按 DroidDeck 导入规则改名的适配器。两条路径均协商到 ICD 7，报告 Vulkan 1.4.363，能创建和销毁启用 Wayland 扩展的 Vulkan 实例。
- [x] 完成 Android 应用构建。O3 debug 变体在 Windows 上验证编译通过（SDK 34 + NDK 27.3.13750724 + Kotlin 2.1 + CMake，资源合并正确）；完整可用 APK 走 CI：`tools/build_local.sh` 支持 `DROIDDECK_O3=1`，新增 [O3 CI workflow](.github/workflows/mali-o3-experimental.yml)（触发 `feature/xring-o3`）已跑通，产出 `com.droiddeck.launcher.mali.o3` / `0.3.2-xring-o3-alpha2` 的完整 APK 并发布到 [xring-o3-latest](https://github.com/seandreamer/DroidDeck-Mali/releases/tag/xring-o3-latest)（`DroidDeck-Xring-O3-debug.apk`，45.5 MB，SHA256 `c24a76cd09162fe7dd29b84256898b58b36e5c2b1bf27c146debe65911d8e707`）。待办：O3 驱动 ZIP（alpha3，本地 WSL 构建、gitignored）仍需发布供平板导入。
- [x] 平板上修正 kbase 节点识别：DroidDeck 把 `/dev/mali0` 同时绑定为 `/dev/dri/renderD306`，proot 会把 `/proc/self/fd/N` 反翻译为该 guest 路径，而 PanVK 的 `pan_kmod_fd_is_kbase()` 只认 `/dev/mali*` 前缀，导致 kbase 后端被跳过（`VK_ERROR_INCOMPATIBLE_DRIVER`，vulkaninfo 报「Failed to detect any valid GPUs」）。[kbase-node.patch](tools/o3-panvk/kbase-node.patch) 在路径名不匹配时回退比较 `st_rdev` 与 `/dev/mali0` 的设备号；补丁已接入 [build.sh](tools/o3-panvk/build.sh)，产出 alpha3 驱动包（`7f1f8493…`）。平板上临时替换已安装驱动的 `libpanvk_backend.so` 验证：`kbase: physical device created`，gamescope 选中 `Mali-G2-Ultra-NX MC16`，会话不再秒退。排查用的临时探针见 [diag](tools/o3-panvk/diag/README.md)（仍留在平板上，验证后清理）。
- [ ] 平板方便调试后，先检查导入、实际 GPU 名称、设备枚举、逻辑设备创建和交换链呈现。确认不会回退到软件渲染，再启动 Steam。**进度：导入、GPU 名称（Mali-G2-Ultra-NX MC16）、设备枚举、gamescope 设备选择已核实（2026-12-16，alpha3 后端）；交换链呈现待验证。Steam 客户端首次下载进行中。**
- [ ] 验证 Gamescope、Steam 和 DXVK 的设备选择，检查是否需要补充 X11 WSI、DMA-BUF 或同步支持。若黑屏或卡死，停止实验并保留日志。
- [ ] 按 [P5R 对照测试方案](docs/o3-p5r-zh.md) 重建基线，比较 720p、900p、冷缓存和热缓存，记录温控与帧时间。之后再决定是否调整默认值。

## 本地交付物与复查入口

| 文件 | 用途 |
| --- | --- |
| [O3 PanVK Alpha 3](artifacts/o3/DroidDeck-Xring-O3-PanVK-alpha3.zip) | 本地实验性 Linux 运行时驱动，约 6 MiB。需要 glibc 2.38 或更高；平板已确认 GPU 枚举与 gamescope 设备选择，画面呈现待验 |
| [SHA256SUMS](artifacts/o3/SHA256SUMS) | 当前构建的校验值。构建产物仅保留在本机 |
| [构建脚本](tools/o3-panvk/build.sh) · [适配器生成](tools/o3-panvk/adapter.py) | 固定源码版本，补齐 Wayland 源文件，应用 [kbase-node.patch](tools/o3-panvk/kbase-node.patch)，交叉编译并打包 |
| [打包校验](tools/o3-panvk/package.py) · [Vulkan 探针](tools/o3-panvk/probe.c) | 模拟导入后的文件名及动态加载，不提交 GPU 工作 |
| [kbase 排查记录](tools/o3-panvk/diag/README.md) · [probe](tools/o3-panvk/diag/kbase-probe.py) | proot 路径翻译导致 kbase 检测失效的探针与结论（临时放在平板运行时里，验证后清理） |

**驱动包不能直接作为 APK 安装。** 原 G615 版应用可能拒绝 O3 型号。QEMU 测试未涉及真实 GPU、显示服务器或游戏。实机（小米平板 9 Pro Max，yingtian / Xring O3）上 alpha3 后端已让 PanVK 经 kbase 创建物理设备并被 gamescope 选中（Mali-G2-Ultra-NX MC16）；Steam 客户端首次下载与交换链呈现仍待观察。编译器对上游部分清屏颜色和纹理拷贝代码给出了可能未初始化的警告，仍需结合实机画面复查。

当前电脑的 WSL Ubuntu 构建目录为 `~/dd-o3`。已有独立工具链和 ARM64 sysroot，在 WSL 中可按以下方式复查。脚本会复用构建目录，下载缺失的源码，不会自动配置新机器的工具链。

```bash
cd ~/dd-o3
source ./env
WORK="$PWD" SYSROOT="$PWD/target" bash "$R/build.sh"
```

构建使用 Meson 1.8.5、Ninja、LLVM/Clang 17、SPIR-V Tools、AArch64 GCC 13、Wayland 协议 1.45 和 QEMU。新包输出到构建目录，复测后再更新工作区的副本和校验值。

---

## 原项目说明（G615 实验分支）

以下兼容性说明和截图来自原项目，不能用作 O3 的测试结果。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="artwork/droiddeck-banner-dark.svg">
    <img alt="DroidDeck" src="artwork/droiddeck-banner-light.svg" width="100%">
  </picture>
</p>

<h1 align="center">DroidDeck — Mali-G615 Experimental Fork</h1>

<p align="center">
  <strong>SteamOS Gaming Mode (Gamescope + Big Picture), KDE Plasma Desktop &amp; Proton (ARM64EC + FEX / WOWBox64 + DXVK) on ARM Mali-G615 Android Devices</strong>
</p>

<p align="center">
  <a href="https://github.com/jdmg28/DroidDeck-Mali/releases/latest"><img src="https://img.shields.io/github/v/release/jdmg28/DroidDeck-Mali?include_prereleases&amp;label=Latest%20Release&amp;color=2ea44f" alt="Latest Release"></a>
  <a href="https://github.com/jdmg28/DroidDeck-Mali/actions"><img src="https://img.shields.io/badge/Build-44%20(v0.3.2--exp1)-blue" alt="Build 44"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-GPL--3.0-orange" alt="License GPL-3.0"></a>
</p>


## Notice ⚠️ This project was made with AI 
---

## 📖 Overview / Descripción General

**DroidDeck-Mali** is an experimental fork of [DroidDeck](https://github.com/Droid-Deck/DroidDeck) engineered to run **Valve's Steam client (Gaming Mode & Desktop Mode)** and **Windows games via ARM64EC Proton (`DroidDeck-Proton` / `GE-Proton`), `FEX-Emu`, `WOWBox64`, and `DXVK`** on **ARM Mali-G615 (Valhall v10)** Android devices without root (developed and tested on **POCO X6 Pro / MediaTek Dimensity 8300-Ultra — Mali-G615 MC6, 8 GB RAM**).

Upstream DroidDeck targets Qualcomm Adreno GPUs (`kgsl` + Mesa Turnip) and blocks Mali GPUs. This fork introduces:
- **Direct `/dev/mali0` (`mali_kbase`) Hardware Vulkan Support** using [`panvk-kbase-android`](https://github.com/zenithblue-oss/panvk-kbase-android) (`v0.1.0-rc3`) paired with DroidDeck's custom **ICD DRM primary-node shim** (`libvulkan_mali_g615_stub.so`) so `gamescope` and `DXVK` can initialize hardware Vulkan without a kernel DRM render node.
- **CPU Software Vulkan Safety Mode (`lavapipe`)** so sessions can also boot with `/dev/mali0` completely isolated from the container.
- **Unified Memory Architecture (UMA) & RAM Optimizations** tailored for 8–12 GB Android devices running Steam + Gamescope + Wine/Proton simultaneously.

---

## 📸 Screenshots / Pruebas en Hardware Real (Mali-G615 MC6)

### 1. In-game execution — *Clicker Heroes* (DirectX 11 → DXVK → PanVK-kbase on Mali-G615) Game menu running in Steam's game mode with errors at **29 FPS** (`29 fps` counter in the top-right corner):

<p align="center">
  <img src="docs/screenshots/Screenshot_2026-10-11-15-54-01-776_com.droiddeck.launcher.mali.g615.jpg" width="90%" alt="Clicker Heroes running at 29 FPS on Mali-G615 in DroidDeck">
</p>

### 2. Steam Gaming Mode (Big Picture / Deck UI on Gamescope)
Full SteamOS Big Picture interface running inside `gamescope` on the phone:

<p align="center">
  <img src="docs/screenshots/Screenshot_2026-10-12-18-04-19-842_com.droiddeck.launcher.mali.g615.jpg" width="90%" alt="Steam Gaming Mode Library on DroidDeck Mali-G615">
</p>

### 3. KDE Plasma 6.7.5 Desktop Mode (`Mali-G615 MC6` Detected)
Full Arch Linux ARM64 KDE Plasma 6.7.5 Wayland desktop session detecting **`Mali-G615 MC6 (Integrated)`** as the graphics processor:

<p align="center">
  <img src="docs/screenshots/Screenshot_2026-10-12-18-06-39-734_com.droiddeck.launcher.mali.g615.jpg" width="90%" alt="KDE Plasma 6.7.5 Desktop Mode showing Mali-G615 MC6 Integrated">
</p>

### 4. In-App GPU Drivers &amp; Components Manager (`Controladores de GPU`)
Selecting the **`Controlador Mali (experimental)`** mode and the imported **`DroidDeck Mali-G615 PanVK-kbase`** runtime driver alongside the native Android **`Vulkan del sistema (Mali)`** display presenter:

<p align="center">
  <img src="docs/screenshots/Screenshot_2026-10-12-19-33-36-765_com.droiddeck.launcher.mali.g615.jpg" width="90%" alt="DroidDeck GPU Drivers screen showing Mali experimental mode and PanVK-kbase driver">
</p>

---

## 🚀 Download & Installation / Descarga e Instalación

Download the latest release from **[Releases](https://github.com/jdmg28/DroidDeck-Mali/releases/latest)**.

### 📦 Release Assets (Separate Files — Do Not Unpack the Driver ZIPs!)

> ⚠️ **IMPORTANT / IMPORTANTE:**
> Each GPU driver is published as its own **separate `.zip` file** on the release page:
> - **`DroidDeck-Mali-G615-PanVK-kbase-beta18.zip`** *(Hardware GPU driver for Mali-G615)*
> - **`DroidDeck-Software-Vulkan-lavapipe.zip`** *(CPU software Vulkan fallback driver)*
>
> **Do NOT extract these `.zip` files and do NOT bundle them inside another `.zip`.**
> Download the driver `.zip` you want and select that `.zip` file **directly** inside the DroidDeck app under **`Components` → `GPU drivers` → `Import`**.
>
> **NO descomprimas los archivos `.zip` de los drivers.** Descarga el archivo `.zip` del driver que necesites e impórtalo **directamente tal cual** dentro de la app DroidDeck en **`Components` → `GPU drivers` → `Import`**.

### Step-by-Step Setup / Pasos de Configuración

1. **Install the APK:**
   Download and install **`DroidDeck-Mali-G615-debug.apk`** (`versionCode 44`, `v0.3.2-exp1`).
2. **Disable Android Phantom Process Killer:**
   In Android **Developer options**, enable **Disable child process restrictions** (*Desactivar las restricciones de procesos secundarios*).
3. **Install the Linux Runtime:**
   Open DroidDeck and install the **Linux Runtime** (~3 GB) and optionally **Desktop & apps** (~1.1 GB).
4. **Import the GPU Driver `.zip` (Do NOT unzip it):**
   - Go to **`Components` → `GPU drivers` → `Import`** (or `Advanced` → `Runtime driver` → `Import`).
   - Select **`DroidDeck-Mali-G615-PanVK-kbase-beta18.zip`** for hardware GPU acceleration on Mali-G615 (`panvk-kbase-v0.1.0-rc3`).
   - *(Optional)* You can also import **`DroidDeck-Software-Vulkan-lavapipe.zip`** if you want a pure CPU software rendering profile.
5. **Enable Experimental Direct GPU Mode for Mali-G615:**
   - When launching **Steam Mode** or **Desktop Mode**, enable **Experimental direct GPU (`/dev/mali0`)** in the mode settings dialog so the container binds `/dev/mali0` and uses `PanVK-kbase`.

---

## 🔧 Key Engineering Changes in This Fork

| Subsystem | Problem on Mali-G615 Android | Solution Implemented in Build 44 |
|---|---|---|
| **Gamescope + `/dev/mali0`** | `gamescope` requires `VK_EXT_physical_device_drm` with a primary DRM node, which `mali_kbase` (`/dev/mali0`) does not expose. | Custom ICD adapter (`libvulkan_mali_g615_stub.so`) wraps `libpanvk_backend.so` (`panvk-kbase-v0.1.0-rc3`) and synthesizes `VK_EXT_physical_device_drm` from `/dev/mali0`'s `st_rdev`. |
| **DXVK UMA Heap Exhaustion** | `PanVK` reports `60%` of system RAM (`~6.6 GiB`) as `DEVICE_LOCAL`, causing DXVK to allocate `256 MiB` chunks and fail with `VK_ERROR_OUT_OF_DEVICE_MEMORY`. | Sets `heap_memory_percent=0.12` (`878 MiB` `< 896 MiB` threshold) so DXVK uses `64 MiB` chunks, paired with `dxvk.maxMemoryBudget=384`, `dxvk.enableMemoryDefrag=False`, and `dxvk.trackPipelineLifetime=False`. |
| **Shader Compilation Stutter** | Steam's x86_64 Fossilize layer and disabled Mesa cache caused shaders to recompile on every launch. | Upgraded to `panvk-kbase-v0.1.0-rc3` (3–5× faster compiler + Android/Linux disk cache), enabled persistent `MESA_SHADER_CACHE_DIR`, and disabled `VK_LAYER_VALVE_steam_fossilize_1`. |
| **Steam / CEF RAM Pressure** | `steamwebhelper` consumed `1.2–1.5 GB` RSS and repeatedly crashed trying to initialize `panvk` in CEF's GPU process. | Wrapped `steamwebhelper` with `--use-gl=disabled` and `VK_ICD_FILENAMES=/dev/null`, reducing `steamwebhelper` memory by ~1 GB with zero GPU process restarts. |
| **Android `lmkd` Container Kills** | Android's `lmkd` killed the entire proot container when a game spiked memory because all processes shared `oom_score_adj=0`. | `libblsession.so` (`tracer.c`) sets `oom_score_adj=200` on the Steam `reaper` process tree via raw `SYS_openat` so `lmkd` only terminates a runaway game, never the container. |
| **Wine Startup Hangs & RAM** | `nsiproxy.sys` hung on Android netlink (`errno 13`), and `explorer.exe` loaded `mesa zink` (`~296 MB` RSS). | Sets `WINEDLLOVERRIDES="...;nsiproxy.sys=d"` for instant network-probe fallback and `WINE_SKIP_OPENGL_GPU_PROBE=1` to keep `explorer.exe` lightweight. |
| **`WOWBox64` & `.wcp` Components** | `WOWBox64` was missing from the UI, `.wcp` XZ archives failed on `ZstdInputStream`, and `wowbox64.dll` lacks a Wine builtin signature. | Added `WOWBox64` tab, dual XZ/Zstd `.wcp` support, automatic staging of `wowbox64.dll` as `system32/libwow64fex.dll` (`libwow64fex=n,b`), and auto-healing of incompatible x86_64 `dxvk-1.x` packages. |

For detailed Spanish documentation on performance tuning and troubleshooting, see [`docs/optimizacion-rendimiento.md`](docs/optimizacion-rendimiento.md) and [`docs/modo-software.md`](docs/modo-software.md).

---

## 📜 Credits & License

- **Upstream Project:** [DroidDeck](https://github.com/Droid-Deck/DroidDeck) (built on WinNative and Bannerlator by [@maxjivi05](https://github.com/maxjivi05)).
- **Mali PanVK-kbase Backend:** [`panvk-kbase-android`](https://github.com/zenithblue-oss/panvk-kbase-android) by [@zenithblue-oss](https://github.com/zenithblue-oss).
- **Proton & Nightly Components:** [The412Banner/Nightlies](https://github.com/The412Banner/Nightlies) (`FEX`, `WOWBox64`, `DXVK`, `VKD3D-Proton`).
- **License:** GPL-3.0 — see [LICENSE](LICENSE). Steam and Proton are trademarks of Valve Corporation; this project is not affiliated with Valve.
