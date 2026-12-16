"""Run the actual guest decision blocks with synthetic device and process names."""
import ctypes
import os
import textwrap
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import unittest


BIN = Path(__file__).resolve().parents[1] / "linuxfs/overlay/usr/local/bin"
BASH = os.environ.get("TEST_BASH", "bash")


class SessionTest(unittest.TestCase):
    def test_extension_probe(self):
        script = (BIN / "droiddeck-mali-check").read_text(encoding="utf8")
        code = script.split("<<'PY'\n", 1)[1].split("\nPY\n", 1)[0]
        compile(code, "droiddeck-mali-check", "exec")
        block = textwrap.dedent(code[code.index("        class Extension"):code.index("    print('DD_MALI_NOTE")])
        for names, valid in [(["surface", "wayland_surface", "xcb_surface", "xlib_surface"], True),
                             (["surface", "wayland_surface"], True), (["surface", "xcb_surface"], False),
                             ([], False)]:
            ns = dict(ctypes=ctypes)

            @ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_char_p,
                              ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p)
            def enum(_, count, props):
                count[0] = len(names)
                if props:
                    dest = ctypes.cast(props, ctypes.POINTER(ns["Extension"]))
                    for i, name in enumerate(names):
                        dest[i].name = ("VK_KHR_" + name).encode()
                return 0

            ns["gipa"] = lambda *_: ctypes.cast(enum, ctypes.c_void_p).value
            with self.subTest(names=names), redirect_stdout(StringIO()) as output:
                if valid:
                    exec(block, ns)
                    self.assertIn("DD_O3_WSI: wayland=1", output.getvalue())
                else:
                    with self.assertRaises(RuntimeError):
                        exec(block, ns)

    def test_syntax(self):
        for name in ("droiddeck-session", "droiddeck-mali-check"):
            subprocess.run([BASH, "-n"], input=(BIN / name).read_bytes(), check=True)

    def test_probe(self):
        script = (BIN / "droiddeck-mali-check").read_text(encoding="utf8")
        block = script[script.index('    if [ "${BL_XRING_O3'):script.index('\nelse\n    echo "DD_MALI_PROBE_SKIPPED')]
        for flag, output, expected in [
            ("1", " deviceName = Mali-G2-Ultra-NX MC16", 0),
            ("1", "driverName = Mali-G2-Ultra-NX", 78),
            ("1", "deviceName = Mali-G2-Ultra-NX2", 78),
            ("1", "deviceName = Mali-G615 MC6", 78),
            ("1", "deviceName = llvmpipe", 78),
            ("0", "deviceName = Mali-G615 MC6", 0),
            ("0", "deviceName = Mali-G2-Ultra-NX MC16", 78),
        ]:
            with self.subTest(flag=flag, output=output):
                result = subprocess.run([BASH, "-c", block], capture_output=True,
                                        env=dict(os.environ, BL_XRING_O3=flag, output=output))
                self.assertEqual(result.returncode, expected, result.stderr)

    def test_affinity_targets(self):
        source = (BIN / "droiddeck-session").read_text(encoding="utf8")
        start = source.index("case $_c in", source.index("web_only=0"))
        case = source[start:source.index("esac", start) + 4]
        loop = 'for _c in steamwebhelper steamrtarm64/steam gamescope P5R.exe; do\n'
        for flag, names in [("1", ["steamwebhelper"]),
                            ("0", ["steamwebhelper", "steamrtarm64/steam", "gamescope"])]:
            result = subprocess.check_output([BASH, "-c", loop + case + '\necho "$_c"; done'],
                                             env=dict(os.environ, web_only=flag), text=True)
            self.assertEqual(result.splitlines(), names)
