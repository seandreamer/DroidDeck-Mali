"""Read-only ADB sampling for Xiaomi yingtian. Output CSV to stdout."""
import argparse
import csv
import re
import shlex
import subprocess
import sys
import time


def presentations(output):
    # SurfaceFlinger --latency returns desired, actual and ready times (ns).
    for line in output.splitlines():
        row = line.split()
        if len(row) == 3 and row[1].isdigit():
            stamp = int(row[1])
            if 0 < stamp < 2**63 - 1:
                yield stamp


def frame_window(stamps, last):
    gap = bool(last and stamps and stamps[0] > last)
    intervals = []
    if gap:
        last = stamps[0]  # Do not count missing history as a single slow frame.
    for stamp in stamps:
        if stamp > last:
            if last:
                intervals.append((stamp - last) / 1e6)
            last = stamp
    intervals.sort()
    timing = [len(intervals), intervals[(95 * len(intervals) - 1) // 100],
              intervals[-1], sum(v > 50 for v in intervals)] if intervals else [""] * 4
    return last, timing + [int(gap)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", default="adb")
    parser.add_argument("-s", "--serial", required=True)
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--layer", help="Exact DroidDeck SurfaceView name from --list")
    parser.add_argument("--list", action="store_true", help="List matching layers and exit")
    args = parser.parse_args()

    def shell(command):
        return subprocess.check_output(
            [args.adb, "-s", args.serial, "shell", command],
            encoding="utf-8", errors="replace", timeout=10).strip()

    if shell("getprop ro.product.device") != "yingtian":
        parser.error("Expected Xiaomi Pad 9 Pro Max (yingtian)")
    if args.list or args.layer:
        layers = shell("dumpsys SurfaceFlinger --list").splitlines()
        if args.list:
            for layer in layers:
                if "droiddeck" in layer.lower():
                    print(layer)
            return
        if args.layer not in layers:
            parser.error("Layer missing. Check --list while playing.")

    def frames():
        if not args.layer:
            return []
        return sorted(set(presentations(shell(
            "dumpsys SurfaceFlinger --latency " + shlex.quote(args.layer)))))

    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["elapsed_s", "cpu0_khz", "cpu4_khz", "cpu8_khz",
                     "available_kib", "thermal_status", "intervals", "p95_ms",
                     "max_ms", "over_50ms", "history_gap"])
    last = max(frames(), default=0)
    start = time.monotonic()
    for i in range(args.seconds):
        time.sleep(max(0, start + i + 1 - time.monotonic()))
        last, timing = frame_window(frames(), last)
        elapsed = time.monotonic() - start
        stats = shell("""
            for p in 0 4 8; do
                cat /sys/devices/system/cpu/cpufreq/policy$p/scaling_cur_freq || echo NA
            done
            grep MemAvailable /proc/meminfo
            dumpsys thermalservice | grep 'Thermal Status:'
        """).splitlines()
        def field(label):
            match = re.search(label + r":\s*(\d+)", "\n".join(stats))
            return match[1] if match else ""

        writer.writerow([round(elapsed, 3), *stats[:3], field("MemAvailable"),
                         field("Thermal Status"), *timing])
        sys.stdout.flush()


if __name__ == "__main__":
    main()
