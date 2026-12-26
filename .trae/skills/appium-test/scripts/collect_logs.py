#!/usr/bin/env python
"""采集各平台设备的故障日志，产出 reports/logs/ 下的原始日志与 summary.json。

约定：平台不可用或设备不在线时写入 skipped 原因，不算失败；采集成功则给出 crash_count 与崩溃摘要。
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

CRASH_PATTERN = re.compile(
    r"FATAL EXCEPTION|ANR in |beginning of crash|Fatal signal|Force finishing|"
    r"uncaught exception|segfault|Kernel panic|CRITICAL",
    re.IGNORECASE,
)
MAX_CRASH_LINES = 50


def run(cmd, timeout=90):
    """执行命令并合并 stdout/stderr，返回 (退出码, 文本)。"""
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout, check=False, errors="replace"
        )
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except FileNotFoundError:
        return 127, f"命令不存在: {cmd[0]}"
    except subprocess.TimeoutExpired:
        return 124, f"命令超时（{timeout}s）: {' '.join(cmd)}"


def write_entry(out_root, platform, device, kind, text, skipped=None, count_crashes=True):
    entry = {
        "platform": platform,
        "device": device,
        "kind": kind,
        "log_file": None,
        "bytes": 0,
        "crash_count": 0,
        "crashes": [],
        "skipped": skipped,
    }
    if skipped:
        return entry
    safe_device = re.sub(r"[^0-9A-Za-z._-]", "_", device)
    log_dir = out_root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / f"{platform}_{safe_device}_{kind}.txt"
    path.write_text(text, encoding="utf-8")
    crashes = [line.strip() for line in text.splitlines() if CRASH_PATTERN.search(line)] if count_crashes else []
    entry.update(
        log_file=str(path),
        bytes=len(text.encode("utf-8")),
        crash_count=len(crashes),
        crashes=crashes[:MAX_CRASH_LINES],
    )
    return entry


def android_entries(out_root, serial=None):
    code, output = run(["adb", "devices"])
    if code != 0:
        return [write_entry(out_root, "android", serial or "-", "logcat", "", f"adb 不可用：{output.strip()}")]
    online = [
        line.split("\t")[0].strip()
        for line in output.splitlines()[1:]
        if line.endswith("device")
    ]
    if serial:
        online = [s for s in online if s == serial] or []
        if not online:
            return [write_entry(out_root, "android", serial, "logcat", "", f"设备 {serial} 不在线")]
    if not online:
        return [write_entry(out_root, "android", "-", "logcat", "", "adb devices 没有在线设备")]

    entries = []
    for dev in online:
        _, logcat = run(["adb", "-s", dev, "logcat", "-d", "-v", "threadtime"], timeout=180)
        # 全量 logcat 只作为上下文留档，崩溃计数以 crash buffer 为准，避免把别的应用日志算进来
        entries.append(write_entry(out_root, "android", dev, "logcat", logcat, count_crashes=False))
        _, crash = run(["adb", "-s", dev, "logcat", "-d", "-b", "crash", "-v", "threadtime"], timeout=120)
        entries.append(write_entry(out_root, "android", dev, "crash", crash))
        _, dropbox = run(["adb", "-s", dev, "shell", "dumpsys", "dropbox", "--print"], timeout=120)
        if dropbox.strip():
            entries.append(write_entry(out_root, "android", dev, "dropbox", dropbox))
    return entries


def ios_entries(out_root):
    if sys.platform != "darwin":
        return [write_entry(out_root, "ios", "-", "syslog", "", "iOS 日志只能在 macOS 执行机采集")]
    code, output = run(["xcrun", "simctl", "list", "devices", "booted"])
    if code != 0:
        return [write_entry(out_root, "ios", "-", "syslog", "", f"simctl 不可用：{output.strip()}")]
    udids = re.findall(r"\(([0-9A-F-]{36})\)\s*\(Booted\)", output)
    if not udids:
        return [write_entry(out_root, "ios", "-", "syslog", "", "没有已启动的模拟器（真机需 idevicesyslog）")]

    entries = []
    for udid in udids:
        _, log = run(
            ["xcrun", "simctl", "spawn", udid, "log", "show", "--last", "15m", "--style", "compact"],
            timeout=180,
        )
        entries.append(write_entry(out_root, "ios", udid, "syslog", log))
    return entries


def windows_entries(out_root):
    if sys.platform != "win32":
        return [write_entry(out_root, "windows", "-", "eventlog", "", "Windows 日志只能在 Windows 执行机采集")]
    entries = []
    for channel in ("Application", "System"):
        _, text = run(["wevtutil", "qe", channel, "/c:300", "/rd:true", "/f:text"], timeout=120)
        entries.append(write_entry(out_root, "windows", f"local_{channel}", "eventlog", text))
    return entries


def linux_entries(out_root):
    if not sys.platform.startswith("linux"):
        return [write_entry(out_root, "linux", "-", "journal", "", "Linux 日志只能在 Linux 执行机采集")]
    code, text = run(["journalctl", "-p", "err", "-n", "300", "--no-pager"], timeout=120)
    if code != 0:
        code, text = run(["dmesg", "-T"], timeout=120)
    return [write_entry(out_root, "linux", "local", "journal", text)]


COLLECTORS = {
    "android": android_entries,
    "ios": ios_entries,
    "windows": windows_entries,
    "linux": linux_entries,
}


def main():
    parser = argparse.ArgumentParser(description="采集各平台设备故障日志")
    parser.add_argument("--platform", default="all", choices=list(COLLECTORS) + ["all"])
    parser.add_argument("--serial", default=None, help="只采集指定 Android serial")
    parser.add_argument("--out", default="reports", help="产物根目录，默认 reports")
    args = parser.parse_args()

    out_root = Path(args.out).resolve()
    out_root.mkdir(parents=True, exist_ok=True)

    targets = list(COLLECTORS) if args.platform == "all" else [args.platform]
    entries = []
    for name in targets:
        if name == "android":
            entries.extend(android_entries(out_root, args.serial))
        else:
            entries.extend(COLLECTORS[name](out_root))

    summary = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "out_root": str(out_root),
        "entries": entries,
    }
    log_dir = out_root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    summary_path = log_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    for entry in entries:
        state = entry["skipped"] or f"崩溃 {entry['crash_count']} 条"
        print(f"[{entry['platform']}] {entry['device']} {entry['kind']} -> {state}")
    print(f"日志清单: {summary_path}")


if __name__ == "__main__":
    main()
