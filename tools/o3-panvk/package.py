"""Pack an experimental Wayland runtime driver, testing DroidDeck's renamed layout."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

root = Path(__file__).resolve().parents[2]
revision = Path(".driver-revision").read_text().strip()
kit = root / "DroidDeck-Mali-G615-driver-0.1.0.zip"
adapter = "libvulkan_droiddeck_mali.so"
backend = "libpanvk_backend.so"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(lib):
    data = lib.read_bytes()
    if not (data[:6] == b"\x7fELF\x02\x01" and data[16:20] == b"\x03\x00\xb7\x00"
            and 0 < len(data) < 96 << 20 and b"libc.so.6\0" in data):
        raise ValueError(f"Invalid ARM64 glibc driver: {lib}")
    dynamic = subprocess.check_output(["readelf", "-d", lib], text=True)
    if any(x in dynamic for x in ("RUNPATH", "RPATH", "libandroid.so", "liblog.so")):
        raise ValueError(dynamic)


for name in [adapter, backend]:
    check(Path("kit", name))
meta = dict(schemaVersion=1, kind="linux-vulkan-icd",
            name="DroidDeck Xring O3 PanVK (Wayland + X11 alpha 3)",
            driverVersion="Mesa 27.0.0-devel " + revision[:8],
            minGlibc="2.38", libc="glibc", vulkanApiVersion="1.4.363",
            gpuVendor="mali", gpu="Mali-G2-Ultra-NX MC16", kernelInterface="mali_kbase CSF",
            backendLibraryName=backend, backendSha256=digest(Path("kit", backend)),
            adapterSha256=digest(Path("kit", adapter)), sourceRevision=revision,
            status="experimental-not-device-validated")
out = Path("DroidDeck-Xring-O3-PanVK-alpha3.zip")
with tempfile.TemporaryDirectory(dir=".") as temp:
    folder = Path(temp)
    archive = folder / out.name
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("meta.json", json.dumps(meta, indent=2))
        for name in [adapter, backend]:
            z.write(Path("kit", name), name)
        z.write("adapter.c", "src/droiddeck_mali_icd.c")
        with zipfile.ZipFile(kit) as original:
            z.writestr("LICENSE.adapter", original.read("LICENSE.adapter"))
        for path in [Path("driver/LICENSE"), Path("driver/THIRD_PARTY_NOTICES.md"),
                     *sorted(Path("driver/LICENSES").glob("*.txt"))]:
            z.write(path, "licenses/" + path.name)
        z.writestr("NOTICE.txt", f"""Experimental ARM64 Linux Wayland + X11 ICD. No hardware validation.
PanVK https://github.com/freefrank/mali-g2-panvk/tree/{revision}/driver
Additional X11 and Wayland helpers from Mesa 26.3.0 and Vulkan-Headers v1.4.363.
The adapter is modified from DroidDeck Mali-G615 0.1.0 for Mali-G2-Ultra-NX.
""")
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:
            raise ValueError("Invalid ZIP")
        (folder / "libvulkan_freedreno.so").write_bytes(z.read(adapter))
        (folder / backend).write_bytes(z.read(backend))
    sysroot = Path(os.environ["SYSROOT"])
    runtime = Path(os.environ.get("ARM_RUNTIME", sysroot / "usr/aarch64-linux-gnu"))
    libs = f"{sysroot}/usr/lib/aarch64-linux-gnu:{runtime}/lib"
    for name in [backend, "libvulkan_freedreno.so"]:
        subprocess.run(["qemu-aarch64", "-L", runtime, "-E", "LD_LIBRARY_PATH=" + libs,
                        "./probe", (folder / name).resolve()], check=True, timeout=30)
    shutil.move(archive, out)
print(digest(out), out)
