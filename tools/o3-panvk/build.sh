#!/usr/bin/env bash
# Build only in a dedicated scratch directory. Never contacts an Android device.
set -euo pipefail
R=$(cd "$(dirname "$0")" && pwd)
: "${SYSROOT:?Point SYSROOT at an ARM64 glibc development sysroot}"
: "${WORK:?Set WORK to a dedicated Linux build directory}"
mkdir -p "$WORK"
cd "$WORK"
SYSROOT=$(realpath "$SYSROOT")
rev=1dad5deafa5d3811c2682ae8fc7e1b782e708f68
if [[ ! -d driver ]]; then
    git init -q upstream
    git -C upstream remote add origin https://github.com/freefrank/mali-g2-panvk.git 2>/dev/null || test "$(git -C upstream remote get-url origin)" = https://github.com/freefrank/mali-g2-panvk.git
    git -C upstream fetch --depth=1 --filter=blob:none origin "$rev"
    git -C upstream -c core.autocrlf=false archive "$rev" driver | tar xf -
    echo "$rev" > .driver-revision
fi
test "$(cat .driver-revision)" = "$rev"
# DroidDeck's runtime also binds the Mali node as a DRM render node and proot rewrites
# /proc/self/fd/N to that guest name; the driver's readlink-only kbase test then misses the node.
# kbase-node.patch falls back to comparing the node's device number with /dev/mali0's.
if ! grep -q "DroidDeck's runtime also exposes the Mali node" driver/src/panfrost/lib/kmod/pan_kmod.c; then
    patch -d driver -p1 --forward --quiet < "$R/kbase-node.patch"
fi
fetch() {
    local path=$1 hash=$2 url=$3
    if [[ ! -f $path ]]; then
        curl --retry 3 -fsSL "$url" -o "$path.part"
        echo "$hash  $path.part" | sha256sum -c -
        mv "$path.part" "$path"
    fi
    echo "$hash  $path" | sha256sum -c -
}
mkdir -p driver/src/loader bin kit
loader=https://raw.githubusercontent.com/chaotic-cx/mesa-mirror/mesa-26.3.0/src/loader
fetch loader26 df10539986887900c54250229140751ffee07dbbca224d58be8e71f6c94b0b3d "$loader/meson.build"
fetch driver/src/loader/loader_wayland_helper.c dec592915f1826f43f5616d2b2f3cb20db7fa619ce451ab3b33772b5215c862f "$loader/loader_wayland_helper.c"
fetch driver/src/loader/loader_wayland_helper.h 84d28496a93221984351a05be20b7d3205adb8a3c1051577b90f5ba73becdbc0 "$loader/loader_wayland_helper.h"
fetch driver/include/vulkan/vulkan_wayland.h 6c4146149d45bcbb5a22c7540feaa396ee9a49f077737c7a343c62de5199fbc7 https://raw.githubusercontent.com/KhronosGroup/Vulkan-Headers/v1.4.363/include/vulkan/vulkan_wayland.h
# The fork's WSI includes the unstable dmabuf header, unlike Mesa 26.3.
sed -n '/^if with_platform_wayland/,/^endif/p' loader26 |
    sed "s/'linux-dmabuf-v1': mod_wl.find_protocol('linux-dmabuf', state : 'stable'/'linux-dmabuf-unstable-v1': mod_wl.find_protocol('linux-dmabuf', state : 'unstable'/" > driver/src/loader/meson.build
echo 'b1ad82527993b917ea8ca83d30b43ad1f82f37eb13219ceba1621ab5f38422aa  driver/src/loader/meson.build' | sha256sum -c -
mkdir -p driver/src/x11
while read -r hash file; do
    case "$file" in
        driver/src/*) url="https://raw.githubusercontent.com/chaotic-cx/mesa-mirror/mesa-26.3.0/${file#driver/}" ;;
        driver/include/vulkan/*) url="https://raw.githubusercontent.com/KhronosGroup/Vulkan-Headers/v1.4.363/${file#driver/}" ;;
        *) exit 1 ;;
    esac
    fetch "$file" "$hash" "$url"
done < "$R/x11.sha256"
bash -e "$R/x11.sh"
common=(-Dbuildtype=release -Dvulkan-drivers=panfrost -Dgallium-drivers= -Dgles1=disabled -Dgles2=disabled -Degl=disabled -Dglx=disabled -Dgbm=disabled -Dtools= -Dvideo-codecs= -Dlibunwind=disabled -Dlmsensors=disabled -Dzstd=disabled)
meson setup hostbuild driver "${common[@]}" -Dmesa-clc=enabled -Dprecomp-compiler=enabled -Dplatforms= -Dllvm=enabled -Dshared-llvm=enabled
tools=(src/compiler/clc/mesa_clc src/compiler/spirv/vtn_bindgen2 src/panfrost/clc/panfrost_compile)
ninja -C hostbuild -j"${JOBS:-6}" "${tools[@]}"
cp "${tools[@]/#/hostbuild/}" bin/
export PATH="$PWD/bin:$PATH"
unset C_INCLUDE_PATH CPLUS_INCLUDE_PATH LIBRARY_PATH PKG_CONFIG_PATH
cat >arm.ini <<CROSS
[binaries]
c = 'aarch64-linux-gnu-gcc'
cpp = 'aarch64-linux-gnu-g++'
ar = 'aarch64-linux-gnu-ar'
strip = 'aarch64-linux-gnu-strip'
pkg-config = 'pkg-config'
[properties]
sys_root = '$SYSROOT'
pkg_config_libdir = '$SYSROOT/usr/lib/aarch64-linux-gnu/pkgconfig:$SYSROOT/usr/share/pkgconfig'
needs_exe_wrapper = true
[built-in options]
c_args = ['--sysroot=$SYSROOT']
cpp_args = ['--sysroot=$SYSROOT']
c_link_args = ['--sysroot=$SYSROOT','-Wl,-rpath-link,$SYSROOT/usr/lib/aarch64-linux-gnu']
cpp_link_args = ['--sysroot=$SYSROOT','-Wl,-rpath-link,$SYSROOT/usr/lib/aarch64-linux-gnu']
[host_machine]
system = 'linux'
cpu_family = 'aarch64'
cpu = 'aarch64'
endian = 'little'
CROSS
meson setup xbuild driver --cross-file arm.ini "${common[@]}" -Db_ndebug=true -Dmesa-clc=system -Dprecomp-compiler=system -Dplatforms=wayland,x11 -Dlegacy-wayland= -Dllvm=disabled -Dperfetto=false -Dvulkan-layers=
ninja -C xbuild -j"${JOBS:-6}" src/panfrost/vulkan/libvulkan_panfrost.so
cp xbuild/src/panfrost/vulkan/libvulkan_panfrost.so kit/libpanvk_backend.so
python3 "$R/adapter.py" adapter.c
cc=(aarch64-linux-gnu-gcc --sysroot="$SYSROOT" -Idriver/include -O2)
"${cc[@]}" -shared -fPIC -fvisibility=hidden -Wl,-z,defs adapter.c -ldl -pthread -o kit/libvulkan_droiddeck_mali.so
"${cc[@]}" "$R/probe.c" -ldl -o probe
aarch64-linux-gnu-strip --strip-unneeded kit/lib{panvk_backend,vulkan_droiddeck_mali}.so
python3 "$R/package.py"
