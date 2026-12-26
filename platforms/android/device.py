"""Android 设备级操作：全部走 adb shell 系统接口，改完回读校验。"""

import subprocess

from utils.driver_factory import get_device

TIMEOUT = 20

# 每个开关按通道优先级排列：先 Android 10+/12+ 的 cmd，再回退旧版 svc
CHANNELS = {
    "bluetooth_on": {
        "on": (("cmd", "bluetooth_manager", "enable"), ("svc", "bluetooth", "enable")),
        "off": (("cmd", "bluetooth_manager", "disable"), ("svc", "bluetooth", "disable")),
    },
    "wifi_on": {
        # 注意 cmd wifi 的取值是 enabled / disabled，不是 enable / disable
        "on": (("cmd", "wifi", "set-wifi-enabled", "enabled"), ("svc", "wifi", "enable")),
        "off": (("cmd", "wifi", "set-wifi-enabled", "disabled"), ("svc", "wifi", "disable")),
    },
}


def serial():
    value = (get_device("android").get("capabilities") or {}).get("appium:deviceName")
    if not value:
        raise RuntimeError("config/devices.yaml 缺少 android 的 appium:deviceName")
    return value


def adb(*args):
    proc = subprocess.run(
        ["adb", "-s", serial(), *args], capture_output=True, text=True, timeout=TIMEOUT, check=False
    )
    if proc.returncode != 0:
        raise RuntimeError(f"adb {' '.join(args)} 失败（退出码 {proc.returncode}）：{proc.stderr.strip()}")
    return proc.stdout


def _read(key):
    return adb("shell", "settings", "get", "global", key).strip() == "1"


def _apply(key, enable):
    """按通道优先级逐个尝试，任一回读生效即返回，全部失败才报错。"""
    for command in CHANNELS[key]["on" if enable else "off"]:
        adb("shell", *command)
        if _read(key) == enable:
            return enable
    raise RuntimeError(f"{key} 未生效，期望 {enable}，实际 {_read(key)}")


def get_bluetooth():
    return _read("bluetooth_on")


def set_bluetooth(enable):
    return _apply("bluetooth_on", enable)


def get_wlan():
    return _read("wifi_on")


def set_wlan(enable):
    return _apply("wifi_on", enable)
