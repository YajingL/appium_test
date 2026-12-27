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


def _current_serial():
    value = (get_device("android").get("capabilities") or {}).get("appium:deviceName")
    if not value:
        raise RuntimeError("config/devices.yaml 缺少 android 的 appium:deviceName")
    return value


def serial():
    """当前上下文设备 SN；双机用例里请给各操作显式传 serial，不要依赖全局上下文。"""
    return _current_serial()


def adb(*args, serial=None):
    # 必须显式按 UTF-8 解码：dumpsys 输出含中文（厂商 ROM），默认按系统 GBK 解码会抛 UnicodeDecodeError 并让 stdout 变成 None
    proc = subprocess.run(
        ["adb", "-s", serial or _current_serial(), *args],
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


def _read(key, serial=None):
    return adb("shell", "settings", "get", "global", key, serial=serial).strip() == "1"


def _apply(key, enable, serial=None):
    """按通道优先级逐个尝试：开关生效有延迟，每条通道后最多轮询回读 3 秒，仍不生效再换通道。"""
    for command in CHANNELS[key]["on" if enable else "off"]:
        adb("shell", *command, serial=serial)
        deadline = time.time() + 3
        while time.time() < deadline:
            if _read(key, serial) == enable:
                return enable
            time.sleep(0.5)
    raise RuntimeError(f"{key} 未生效，期望 {enable}，实际 {_read(key, serial)}")


def get_bluetooth(serial=None):
    return _read("bluetooth_on", serial)


def set_bluetooth(enable, serial=None):
    return _apply("bluetooth_on", enable, serial)


def get_wlan(serial=None):
    return _read("wifi_on", serial)


def set_wlan(enable, serial=None):
    return _apply("wifi_on", enable, serial)


# ---------- 冒烟：亮灭屏、回到桌面 ----------

def is_screen_on(serial=None):
    output = adb("shell", "dumpsys", "power", serial=serial)
    for line in output.splitlines():
        if line.strip().startswith("mWakefulness="):
            return "Awake" in line
    raise RuntimeError("dumpsys power 未返回 mWakefulness")


def screen_on(serial=None):
    adb("shell", "input", "keyevent", "KEYCODE_WAKEUP", serial=serial)
    return is_screen_on(serial)


def screen_off(serial=None):
    adb("shell", "input", "keyevent", "KEYCODE_SLEEP", serial=serial)
    return is_screen_on(serial)


def current_focus(serial=None):
    output = adb("shell", "dumpsys", "window", serial=serial)
    for line in output.splitlines():
        if "mCurrentFocus" in line:
            return line.split("mCurrentFocus=")[-1].strip()
    return ""


def press_home(serial=None):
    adb("shell", "input", "keyevent", "KEYCODE_HOME", serial=serial)
    return current_focus(serial)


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


def is_locked(serial=None):
    return "NotificationShade" in current_focus(serial)


def unlock(pin=None, serial=None):
    """唤醒并解锁；有 PIN 时自动输入。返回是否已解锁。"""
    if not is_screen_on(serial):
        screen_on(serial)
    adb("shell", "wm", "dismiss-keyguard", serial=serial)
    adb("shell", "cmd", "statusbar", "collapse", serial=serial)
    if not is_locked(serial):
        return True
    pin = pin if pin is not None else configured_pin()
    if not pin:
        return False
    adb("shell", "input", "text", str(pin), serial=serial)
    adb("shell", "input", "keyevent", "KEYCODE_ENTER", serial=serial)
    for _ in range(10):
        if not is_locked(serial):
            return True
        time.sleep(1)
    return False


# ---------- 功能：蓝牙扫描、WLAN 状态 ----------

def bluetooth_bonded_devices(serial=None):
    """读取 dumpsys 中已配对设备地址列表；该设备无配对项时返回空列表。"""
    output = adb("shell", "dumpsys", "bluetooth_manager", serial=serial)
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


def wifi_status(serial=None):
    """返回 {'enabled': bool, 'ssid': str|None, 'connected': str|None}。"""
    output = adb("shell", "cmd", "wifi", "status", serial=serial)
    enabled = "Wifi is enabled" in output
    match = re.search(r'WifiInfo: SSID: "([^"]+)"', output)
    connected = re.search(r'Wifi is connected to "([^"]+)"', output)
    return {
        "enabled": enabled,
        "ssid": match.group(1) if match else None,
        "connected": connected.group(1) if connected else None,
    }


def wifi_scan_ssids(serial=None):
    """返回扫描到的 SSID 列表（去重，过滤隐藏项）。"""
    output = adb("shell", "cmd", "wifi", "list-scan-results", serial=serial)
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


# ---------- 配置读取：业务应用、车联入口、可连接网络 ----------

def business_packages():
    """需要在用例前后清理数据的业务应用清单。"""
    packages = get_device("android").get("businessPackages") or []
    if not packages:
        raise RuntimeError("config/devices.yaml 的 android.businessPackages 未配置")
    return list(packages)


def clear_app_data(package, serial=None):
    """清空应用数据（含登录态、协议同意记录），返回是否清理成功。"""
    return "Success" in adb("shell", "pm", "clear", package, serial=serial)


def clear_business_data(serial=None):
    """清理配置里所有业务应用的数据，返回被清理的包名列表。"""
    return [package for package in business_packages() if clear_app_data(package, serial)]


def car_app():
    """返回荣耀车联的 (package, activity)。"""
    config = get_device("android").get("carLink") or {}
    package = config.get("package")
    activity = config.get("activity")
    if not package or not activity:
        raise RuntimeError("config/devices.yaml 缺少 android.carLink 的 package / activity")
    return package, activity


def wifi_networks():
    """可连接的 WLAN 列表，每项含 ssid / password / security。"""
    networks = get_device("android").get("wifiNetworks") or []
    if not networks:
        raise RuntimeError("config/devices.yaml 的 android.wifiNetworks 未配置")
    return list(networks)


def wifi_network(ssid=None):
    """按 ssid 取网络配置，不传则取第一条。"""
    networks = wifi_networks()
    if ssid is None:
        return networks[0]
    for network in networks:
        if network.get("ssid") == ssid:
            return network
    raise RuntimeError(f"wifiNetworks 里没有 {ssid}，现有 {[n.get('ssid') for n in networks]}")


# ---------- 功能 1 级：WLAN 连接与连接数据清理 ----------

def wifi_saved_networks(serial=None):
    """已保存的 WLAN 列表，每项含 id / ssid / security。"""
    output = adb("shell", "cmd", "wifi", "list-networks", serial=serial)
    networks = []
    for line in output.splitlines():
        match = re.match(r"^\s*(\d+)\s+(.+?)\s+(\S+)\s*$", line)
        if match:
            networks.append({"id": match.group(1), "ssid": match.group(2), "security": match.group(3)})
    return networks


def wifi_forget(ssids=None, serial=None):
    """删除已保存的 WLAN。默认只删 wifiNetworks 里的测试网络，避免清掉用户其它网络。"""
    targets = set(ssids) if ssids else {network.get("ssid") for network in wifi_networks()}
    removed = []
    for network in wifi_saved_networks(serial):
        if network["ssid"] in targets:
            adb("shell", "cmd", "wifi", "forget-network", network["id"], serial=serial)
            removed.append(network["ssid"])
    return removed


def wifi_connect(ssid, password=None, security="wpa2", timeout=40, serial=None):
    """连接指定网络并等待生效。"""
    set_wlan(True, serial)
    if password:
        adb("shell", "cmd", "wifi", "connect-network", ssid, security, password, serial=serial)
    else:
        adb("shell", "cmd", "wifi", "connect-network", ssid, "open", serial=serial)
    deadline = time.time() + timeout
    while time.time() < deadline:
        if wifi_status(serial)["ssid"] == ssid:
            return True
        time.sleep(2)
    return False


def connect_configured_wifi(ssid=None, serial=None):
    """按 wifiNetworks 配置连接网络，返回连接后的状态（通用能力，各厂商同一套实现）。"""
    network = wifi_network(ssid)
    if not wifi_connect(network["ssid"], network.get("password"), network.get("security", "wpa2"), serial=serial):
        raise AssertionError(f"WLAN 未能连接到 {network['ssid']}")
    return wifi_status(serial)


# ---------- 蓝牙配对数据清理 ----------

def bluetooth_forget_all(serial=None):
    """删除所有已配对设备；ROM 未开放解绑接口时抛错，而不是假装清干净。"""
    bonds = bluetooth_bonded_devices(serial)
    if not bonds:
        return []
    if not get_bluetooth(serial):
        set_bluetooth(True, serial)
    for address in bonds:
        for command in (
            ("cmd", "bluetooth_manager", "unbond", address),
            ("cmd", "bluetooth", "unpair", address),
        ):
            try:
                adb("shell", *command, serial=serial)
            except RuntimeError:
                continue
    remaining = bluetooth_bonded_devices(serial)
    if remaining:
        raise RuntimeError(f"蓝牙配对未清除：{remaining}，当前 ROM 未开放 adb 解绑接口")
    return bonds


# ---------- 用例基线：执行前后统一状态 ----------

def reset_baseline(serial=None):
    """用例执行前后的固定标准状态，各厂商、单机双机通用。

    回桌面 -> 清业务应用数据 -> 关蓝牙并清配对 -> 关 WLAN 并清测试网络。
    用例开始前与结束后各调用一次，保证每条用例起点一致、结束后不留脏数据。
    """
    screen_on(serial)
    press_home(serial)
    result = {"apps": clear_business_data(serial)}

    if get_bluetooth(serial):
        set_bluetooth(False, serial)
    result["bluetooth_bonds"] = bluetooth_forget_all(serial)

    if get_wlan(serial):
        set_wlan(False, serial)
    result["wifi_forgotten"] = wifi_forget(serial=serial)
    return result

