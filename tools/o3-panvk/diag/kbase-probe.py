import ctypes
import errno
import os
import struct
import sys

# Minimal kbase ioctl probe for the O3 device (/dev/mali0). Prints results; never crashes the
# wrapping vulkaninfo.
def ioc(dir_, type_, nr, size):
    return (dir_ << 30) | (size << 16) | (type_ << 8) | nr

IOCTL_TYPE = 0x80
VC_SIZE = 4
IOW = 1
IOR = 2
IOWR = 3
CSF_VERSION_CHECK = ioc(IOWR, IOCTL_TYPE, 52, VC_SIZE)
LEGACY_VERSION_CHECK = ioc(IOWR, IOCTL_TYPE, 0, VC_SIZE)
SET_FLAGS = ioc(IOW, IOCTL_TYPE, 1, 4)
GET_GPUPROPS = ioc(IOW, IOCTL_TYPE, 3, 16)

libc = ctypes.CDLL("libc.so.6", use_errno=True)
libc.ioctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_void_p]
libc.ioctl.restype = ctypes.c_int

def ioctl(fd, req, buf):
    ctypes.set_errno(0)
    r = libc.ioctl(fd, req, ctypes.byref(buf))
    return r, ctypes.get_errno()

def probe_open(label):
    try:
        fd = os.open("/dev/mali0", os.O_RDWR | os.O_CLOEXEC)
    except OSError as e:
        print(f"O3PROBE open {label} failed errno={e.errno} ({errno.errorcode.get(e.errno, '?')}): {e}", flush=True)
        return None
    try:
        target = os.readlink(f"/proc/self/fd/{fd}")
    except OSError as e:
        target = f"<readlink failed errno={e.errno}>"
    print(f"O3PROBE open {label} ok fd={fd} readlink={target}", flush=True)
    return fd

try:
    st = os.stat("/dev/mali0")
    print(f"O3PROBE stat /dev/mali0 ok rdev={st.st_rdev}", flush=True)
except OSError as e:
    print(f"O3PROBE stat /dev/mali0 failed errno={e.errno}: {e}", flush=True)

# Version handshake: CSF (52) first, then legacy (0), each on a fresh fd like the driver does.
fd = probe_open("csf-version")
if fd is not None:
    vc = (ctypes.c_uint16 * 2)(1, 21)
    r, e = ioctl(fd, CSF_VERSION_CHECK, vc)
    print(f"O3PROBE ioctl CSF_VERSION_CHECK(1.21) ret={r} errno={e} returned=({vc[0]},{vc[1]})", flush=True)
    os.close(fd)

fd = probe_open("legacy-version")
if fd is not None:
    vc = (ctypes.c_uint16 * 2)(11, 31)
    r, e = ioctl(fd, LEGACY_VERSION_CHECK, vc)
    print(f"O3PROBE ioctl VERSION_CHECK(11.31) ret={r} errno={e} returned=({vc[0]},{vc[1]})", flush=True)
    os.close(fd)

# GET_GPUPROPS size query (buffer=0, size=0): the return value is the byte count on success.
fd = probe_open("gpuprops")
if fd is not None:
    buf = (ctypes.c_uint8 * 16)()
    struct.pack_into("<QII", buf, 0, 0, 0, 0)
    r, e = ioctl(fd, GET_GPUPROPS, buf)
    print(f"O3PROBE ioctl GET_GPUPROPS size-query ret={r} errno={e}", flush=True)
    if r > 0 and r < (1 << 20):
        data = (ctypes.c_uint8 * r)()
        struct.pack_into("<QII", buf, 0, ctypes.addressof(data), r, 0)
        r2, e2 = ioctl(fd, GET_GPUPROPS, buf)
        print(f"O3PROBE ioctl GET_GPUPROPS read ret={r2} errno={e2} size={r}", flush=True)
        if r2 >= 0:
            raw = bytes(data[: min(r, r2 if r2 > 0 else r)])
            print(f"O3PROBE gpuprops head hex={raw[:64].hex()}", flush=True)
    os.close(fd)

# Let the real probe run; its failure is what mali-check sees today.
try:
    os.execv("/usr/bin/vulkaninfo", ["vulkaninfo"] + sys.argv[1:])
except Exception as exc:
    print(f"O3PROBE exec vulkaninfo failed: {exc}", flush=True)
    sys.exit(1)
