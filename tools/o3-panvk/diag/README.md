# O3 kbase bring-up diagnostics

Temporary device-side probes used to find why PanVK's kbase backend did not enumerate the GPU
on the Xiaomi Pad 9 Pro Max (yingtian, Xring O3). They are not part of the app or the driver
package.

## Cause found

DroidDeck's runtime binds `/dev/mali0` both at its own path and as a DRM render node
(`/dev/dri/renderD306`) for libdrm. proot rewrites the target of `/proc/self/fd/N` back to that
guest name, so a descriptor opened as `/dev/mali0` reports `/dev/dri/renderD306`. The driver's
`pan_kmod_fd_is_kbase()` only accepted a `/dev/mali` prefix and skipped the kbase backend
(`VK_ERROR_INCOMPATIBLE_DRIVER`; the loader printed "Failed to detect any valid GPUs in the
current config"). `tools/o3-panvk/kbase-node.patch` falls back to comparing the descriptor's
`st_rdev` with `/dev/mali0`'s when the path does not match.

Device confirmation (session.log):

```
O3PROBE open csf-version ok fd=5 readlink=/dev/dri/renderD306
O3PROBE ioctl CSF_VERSION_CHECK(1.21) ret=0 errno=0
O3PROBE ioctl GET_GPUPROPS size-query ret=781 errno=0
MESA: info: kbase: physical device created
[gamescope] vulkan: selecting physical device 'Mali-G2-Ultra-NX MC16'
```

## Files

- `kbase-probe.py` — opens `/dev/mali0` and issues `KBASE_IOCTL_CSF_VERSION_CHECK` (52), the
  legacy `VERSION_CHECK` (0) and `GET_GPUPROPS` (3), printing the fd, readlink path and
  errno/return values. Runs inside the guest runtime (python3).
- `vulkaninfo` — wrapper that runs `kbase-probe.py`, then execs `/usr/bin/vulkaninfo "$@"`;
  staged as `usr/local/bin/vulkaninfo` inside the runtime so `droiddeck-mali-check` finds it
  on PATH first. It does not change the real result.

## Staging on the tablet (not needed once alpha 3 is installed)

The probe and wrapper are written into the runtime rootfs through `adb shell run-as` (base64 on
the command line; `/sdcard/Android/data` is not readable from the `runas_app` domain):

```
run-as <package> sh -c 'echo <base64> | base64 -d > /data/user/0/<package>/files/linuxfs/usr/local/bin/kbase-probe.py'
run-as <package> sh -c 'echo <base64> | base64 -d > /data/user/0/<package>/files/linuxfs/usr/local/bin/vulkaninfo'
run-as <package> sh -c 'chmod 755 /data/user/0/<package>/files/linuxfs/usr/local/bin/kbase-probe.py /data/user/0/<package>/files/linuxfs/usr/local/bin/vulkaninfo'
```

Mesa startup logging is enabled through the app's own environment file at
`/sdcard/Android/data/<package>/files/droiddeck-env`:

```
PANVK_G2_DIAGNOSTICS=1
PANVK_DEBUG=startup
```

Remove the wrapper and probe from the runtime after the diagnosis:

```
run-as <package> sh -c 'rm -f /data/user/0/<package>/files/linuxfs/usr/local/bin/vulkaninfo /data/user/0/<package>/files/linuxfs/usr/local/bin/kbase-probe.py'
```
