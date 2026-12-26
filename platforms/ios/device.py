"""iOS 设备级操作：仅 simctl 与 libimobiledevice 真实支持的能力，其余明确报错。"""

import re
import subprocess

TIMEOUT = 60


def _run(cmd):
    proc = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=TIMEOUT, check=False
    )
    if proc.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} 失败：{(proc.stderr or proc.stdout).strip()[:300]}")
    return proc.stdout


def booted_udids():
    output = _run(["xcrun", "simctl", "list", "devices", "booted"])
    return re.findall(r"\(([0-9A-F-]{36})\)\s*\(Booted\)", output)


def boot(udid):
    _run(["xcrun", "simctl", "boot", udid])


def shutdown(udid):
    _run(["xcrun", "simctl", "shutdown", udid])


def grant_permission(bundle_id, service="photos", udid="booted"):
    _run(["xcrun", "simctl", "privacy", udid, "grant", service, bundle_id])


def set_status_bar_override(udid="booted", time="9:41", battery=100):
    _run(
        ["xcrun", "simctl", "status_bar", udid, "override", "--time", time, "--batteryLevel", str(battery)]
    )


def get_bluetooth():
    raise NotImplementedError("iOS 没有可脚本化的蓝牙状态查询接口，只能通过 XCUITest 操作设置页")


def set_bluetooth(enable):
    raise NotImplementedError("iOS 没有可脚本化的蓝牙开关接口，只能通过 XCUITest 操作设置页")


def get_wlan():
    raise NotImplementedError("iOS 没有可脚本化的 WLAN 状态查询接口")


def set_wlan(enable):
    raise NotImplementedError("iOS 没有可脚本化的 WLAN 开关接口")
