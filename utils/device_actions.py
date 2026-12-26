"""设备级操作：按平台走系统接口改设备状态，改完回读校验。

UI 上点开关不算设备级操作；这里只做系统接口，权限不足或平台不支持时直接抛错。
"""

import re
import subprocess
import sys

from utils.driver_factory import get_device

TIMEOUT = 20


def _run(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT, check=False)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def _android_serial():
    serial = (get_device("android").get("capabilities") or {}).get("appium:deviceName")
    if not serial:
        raise RuntimeError("config/devices.yaml 缺少 android 的 appium:deviceName")
    return serial


def _adb(serial, *args):
    code, output = _run(["adb", "-s", serial, *args])
    if code != 0:
        raise RuntimeError(f"adb {args[0]} 执行失败（退出码 {code}）：{output.strip()}")
    return output


def get_bluetooth(platform):
    """读当前蓝牙开关状态，返回 True/False。"""
    if platform == "android":
        return _adb(_android_serial(), "shell", "settings", "get", "global", "bluetooth_on").strip() == "1"
    if platform == "linux":
        _, output = _run(["bluetoothctl", "show"])
        match = re.search(r"Powered:\s*(yes|no)", output)
        if not match:
            raise RuntimeError(f"bluetoothctl show 未返回 Powered 字段：{output.strip()[:200]}")
        return match.group(1) == "yes"
    if platform == "windows":
        code, output = _run(["powershell", "-NoProfile", "-Command", "(Get-Service bthserv).Status"])
        if code != 0:
            raise RuntimeError(f"读取 bthserv 服务状态失败：{output.strip()}")
        return "Running" in output
    if platform == "ios":
        raise RuntimeError("iOS 没有可脚本化的蓝牙开关接口，只能走 XCUITest 操作设置页")
    raise RuntimeError(f"不支持的平台 {platform}")


def set_bluetooth(platform, enable):
    """切换蓝牙并回读校验，返回切换后的状态。"""
    if platform == "android":
        serial = _android_serial()
        _adb(serial, "shell", "cmd", "bluetooth_manager", "enable" if enable else "disable")
        actual = get_bluetooth(platform)
        if actual != enable:
            # Android 12 之前没有 cmd 子命令，回退 svc
            _adb(serial, "shell", "svc", "bluetooth", "enable" if enable else "disable")
            actual = get_bluetooth(platform)
    elif platform == "linux":
        _run(["bluetoothctl", "power", "on" if enable else "off"])
        actual = get_bluetooth(platform)
    elif platform == "windows":
        action = "Start-Service" if enable else "Stop-Service"
        code, output = _run(["powershell", "-NoProfile", "-Command", f"{action} bthserv -ErrorAction Stop"])
        if code != 0:
            raise RuntimeError(f"{action} bthserv 失败，通常需要管理员权限：{output.strip()}")
        actual = get_bluetooth(platform)
    else:
        raise RuntimeError(f"平台 {platform} 不支持脚本化蓝牙开关")

    if actual != enable:
        raise RuntimeError(f"{platform} 蓝牙状态未生效，期望 {enable}，实际 {actual}")
    return actual


SUPPORTED = ("android", "ios", "windows", "linux")


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in SUPPORTED:
        raise SystemExit(f"用法: python -m utils.device_actions <{'|'.join(SUPPORTED)}> [on|off]")
    target = sys.argv[1]
    if len(sys.argv) >= 3:
        print(f"{target} 蓝牙 -> {set_bluetooth(target, sys.argv[2].lower() == 'on')}")
    else:
        print(f"{target} 蓝牙当前状态: {get_bluetooth(target)}")
