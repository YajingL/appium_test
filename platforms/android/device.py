"""Android 设备级操作：全部走 adb shell 系统接口，改完回读校验。"""

import os
import re
import subprocess
import time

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
    # 必须显式按 UTF-8 解码：dumpsys 输出含中文（厂商 ROM），默认按系统 GBK 解码会抛 UnicodeDecodeError 并让 stdout 变成 None
    proc = subprocess.run(
        ["adb", "-s", serial(), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=TIMEOUT,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"adb {' '.join(args)} 失败（退出码 {proc.returncode}）：{proc.stderr.strip()}")
    return proc.stdout or ""


def app_component():
    """返回配置里的 (appPackage, appActivity)。"""
    capabilities = get_device("android").get("capabilities") or {}
    package = capabilities.get("appium:appPackage")
    activity = capabilities.get("appium:appActivity")
    if not package or not activity:
        raise RuntimeError("config/devices.yaml 缺少 android 的 appPackage / appActivity")
    return package, activity


def configured_pin():
    """锁屏 PIN：环境变量优先，其次 devices.yaml 的 lockscreenPin。"""
    return os.environ.get("APPIUM_ANDROID_PIN") or str(get_device("android").get("lockscreenPin") or "")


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


# ---------- 冒烟：亮灭屏、回到桌面 ----------

def is_screen_on():
    output = adb("shell", "dumpsys", "power")
    for line in output.splitlines():
        if line.strip().startswith("mWakefulness="):
            return "Awake" in line
    raise RuntimeError("dumpsys power 未返回 mWakefulness")


def screen_on():
    adb("shell", "input", "keyevent", "KEYCODE_WAKEUP")
    return is_screen_on()


def screen_off():
    adb("shell", "input", "keyevent", "KEYCODE_SLEEP")
    return is_screen_on()


def current_focus():
    output = adb("shell", "dumpsys", "window")
    for line in output.splitlines():
        if "mCurrentFocus" in line:
            return line.split("mCurrentFocus=")[-1].strip()
    return ""


def press_home():
    adb("shell", "input", "keyevent", "KEYCODE_HOME")
    return current_focus()


# ---------- 性能：启动耗时 ----------

def launch_app(package, activity, cold=True):
    """返回启动耗时（毫秒），cold=True 时先 force-stop。"""
    if cold:
        adb("shell", "am", "force-stop", package)
    output = adb("shell", "am", "start", "-W", "-n", f"{package}/{activity}")
    elapsed = {}
    for line in output.splitlines():
        for key in ("TotalTime", "WaitTime"):
            if line.startswith(f"{key}:"):
                elapsed[key] = int(line.split(":", 1)[1].strip())
    if elapsed:
        return elapsed.get("TotalTime", elapsed["WaitTime"])
    raise RuntimeError(f"am start -W 未返回耗时：{output.strip()[:200]}")


def is_locked():
    return "NotificationShade" in current_focus()


def unlock(pin=None):
    """唤醒并解锁；有 PIN 时自动输入。返回是否已解锁。"""
    if not is_screen_on():
        screen_on()
    adb("shell", "wm", "dismiss-keyguard")
    adb("shell", "cmd", "statusbar", "collapse")
    if not is_locked():
        return True
    pin = pin if pin is not None else configured_pin()
    if not pin:
        return False
    adb("shell", "input", "text", str(pin))
    adb("shell", "input", "keyevent", "KEYCODE_ENTER")
    for _ in range(10):
        if not is_locked():
            return True
        time.sleep(1)
    return False


# ---------- 功能：蓝牙扫描、WLAN 状态 ----------

def bluetooth_bonded_devices():
    """读取 dumpsys 中已配对设备地址列表；该设备无配对项时返回空列表。"""
    output = adb("shell", "dumpsys", "bluetooth_manager")
    devices, in_block = [], False
    for line in output.splitlines():
        if "Bonded devices:" in line:
            in_block = True
            continue
        if in_block:
            stripped = line.strip()
            if not stripped:
                break
            match = re.match(r"([0-9A-F]{2}:){5}[0-9A-F]{2}", stripped)
            if match:
                devices.append(match.group(0))
    return devices


def wifi_status():
    """返回 {'enabled': bool, 'ssid': str|None, 'connected': str|None}。"""
    output = adb("shell", "cmd", "wifi", "status")
    enabled = "Wifi is enabled" in output
    match = re.search(r'WifiInfo: SSID: "([^"]+)"', output)
    connected = re.search(r'Wifi is connected to "([^"]+)"', output)
    return {
        "enabled": enabled,
        "ssid": match.group(1) if match else None,
        "connected": connected.group(1) if connected else None,
    }


def wifi_scan_ssids():
    """返回扫描到的 SSID 列表（去重，过滤隐藏项）。"""
    output = adb("shell", "cmd", "wifi", "list-scan-results")
    ssids = []
    for line in output.splitlines()[1:]:
        parts = line.split()
        if len(parts) < 5:
            continue
        ssid = parts[4]
        if ssid and ssid.lower() not in ("null", "nan") and ssid not in ssids:
            ssids.append(ssid)
    if not ssids:
        raise RuntimeError("cmd wifi list-scan-results 未返回任何 SSID")
    return ssids


def wifi_reconnect(ssid, timeout=30):
    """关掉再开启 WLAN，等待自动重连回指定 SSID。"""
    set_wlan(False)
    set_wlan(True)
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = wifi_status()
        if status["ssid"] == ssid:
            return True
        time.sleep(2)
    return False

