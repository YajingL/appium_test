"""按平台创建 Appium driver 或 Airtest device，启动参数统一来自 config/devices.yaml。"""

import importlib
import os
import socket
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "devices.yaml"

PLATFORMS = ("android", "ios", "windows", "linux")


def load_devices():
    if not CONFIG_PATH.exists():
        raise RuntimeError(f"缺少设备配置 {CONFIG_PATH}")
    with CONFIG_PATH.open(encoding="utf-8") as fp:
        return yaml.safe_load(fp) or {}


def get_device(platform, serial=None):
    devices = load_devices()
    if platform not in devices:
        raise RuntimeError(f"config/devices.yaml 缺少 {platform} 段配置")
    config = dict(devices[platform])
    serial = serial or current_serial(platform)
    capabilities = dict(config.get("capabilities") or {})
    for entry in configured_devices(platform):
        if entry["serial"] == serial:
            capabilities.update(entry.get("capabilities") or {})
            # 设备级字段（如自己的 server_url）覆盖平台公共值
            for key, value in entry.items():
                if key not in ("capabilities", "serial"):
                    config[key] = value
            break
    if platform == "android":
        capabilities["appium:deviceName"] = serial
    elif platform == "ios" and serial != "local":
        capabilities.setdefault("appium:udid", serial)
    config["capabilities"] = capabilities
    config["serial"] = serial
    return config


# ---------- 多设备：配置清单、在线识别、当前执行设备 ----------

_CURRENT = {}


def configured_devices(platform):
    """该平台配置的设备清单。未写 devices 列表时按单机处理（serial 取 deviceName / udid，否则 local）。"""
    devices = load_devices()
    if platform not in devices:
        raise RuntimeError(f"config/devices.yaml 缺少 {platform} 段配置")
    entries = devices[platform].get("devices")
    if entries:
        return [dict(entry) for entry in entries]
    capabilities = devices[platform].get("capabilities") or {}
    serial = capabilities.get("appium:deviceName") or capabilities.get("appium:udid") or "local"
    return [{"serial": serial}]


def current_serial(platform):
    """当前用例正在操作的设备 SN，未指定时取配置清单第一台。"""
    return _CURRENT.get(platform) or configured_devices(platform)[0]["serial"]


def set_current_serial(platform, serial):
    if serial:
        _CURRENT[platform] = serial


class use_device:
    """临时把某平台上下文切到指定 SN（with 语句结束恢复原设备），双机交替操作时使用。"""

    def __init__(self, platform, serial):
        self.platform = platform
        self.serial = serial
        self.previous = None

    def __enter__(self):
        self.previous = _CURRENT.get(self.platform)
        set_current_serial(self.platform, self.serial)
        return get_device(self.platform, self.serial)

    def __exit__(self, *exc):
        set_current_serial(self.platform, self.previous)
        return False


def online_serials(platform):
    """当前真正在线、可执行的设备 SN。Android 以 adb devices 为准；其它平台按配置清单返回。"""
    entries = configured_devices(platform)
    if platform != "android":
        return [entry["serial"] for entry in entries]
    try:
        proc = subprocess.run(
            ["adb", "devices"], capture_output=True, text=True, errors="replace", timeout=15, check=False
        )
        output = proc.stdout or ""
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []
    online = {line.split("\t")[0] for line in output.splitlines()[1:] if line.endswith("device")}
    return [entry["serial"] for entry in entries if entry["serial"] in online]


def vendor_of(platform, serial):
    """设备的厂商标识（honor / oppo 等），用于路由到对应厂商 business；未配置返回 None。"""
    for entry in configured_devices(platform):
        if entry["serial"] == serial:
            return entry.get("vendor")
    return None


def online_by_vendor(platform):
    """当前在线设备按厂商分组：{vendor: serial}，同一厂商取第一台在线设备。"""
    result = {}
    for serial in online_serials(platform):
        vendor = vendor_of(platform, serial)
        if vendor and vendor not in result:
            result[vendor] = serial
    return result


def for_vendor(platform="android", vendor=None, serial=None):
    """按厂商路由到 platforms/<platform>/<vendor>_business.py（如 honor_business.py / oppo_business.py）。

    设备级 device.py 与通用 UI 级 ui.py 各厂商共用，厂商差异（开关文案、文件路径、
    应用界面操作）只放在厂商业务模块里。vendor 不传时取该设备在 devices.yaml 的 vendor。
    """
    if vendor is None:
        vendor = vendor_of(platform, serial or current_serial(platform))
    if not vendor:
        raise RuntimeError(f"config/devices.yaml 的 {platform}.devices 未配置 vendor，无法选择厂商业务模块")
    module = f"platforms.{platform}.{vendor}_business"
    try:
        return importlib.import_module(module)
    except ModuleNotFoundError as exc:
        raise RuntimeError(f"缺少厂商业务模块 {module.replace('.', '/')}.py") from exc


def _is_placeholder(value):
    return isinstance(value, str) and "<" in value and ">" in value


def _assert_configured(platform, capabilities):
    missing = [key for key, value in capabilities.items() if _is_placeholder(value)]
    if missing:
        raise RuntimeError(
            f"{platform} 的启动参数未配置：{', '.join(missing)}，请在 config/devices.yaml 填写实际值"
        )


def _port_open(host, port, timeout=1.0):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _preflight_android(capabilities):
    serial = capabilities.get("appium:deviceName")
    try:
        output = subprocess.run(
            ["adb", "devices"], capture_output=True, text=True, timeout=15, check=False
        ).stdout
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"Android 前置检查失败：adb 不可用（{exc}）") from exc
    online = [line.split("\t")[0] for line in output.splitlines()[1:] if line.endswith("device")]
    if not online:
        raise RuntimeError("Android 前置检查失败：adb devices 没有在线设备")
    if serial and not _is_placeholder(serial) and serial not in online:
        raise RuntimeError(
            f"Android 前置检查失败：配置的 deviceName {serial} 不在线，当前在线 {', '.join(online)}"
        )


def _preflight_ios():
    if sys.platform != "darwin":
        raise RuntimeError("iOS 用例只能在 macOS 执行机运行（需要 Xcode 与 WebDriverAgent）")


def _preflight_windows(device):
    winappdriver_url = device.get("winappdriver_url", "http://127.0.0.1:4725")
    parsed = urlparse(winappdriver_url)
    port = parsed.port or 4725
    if not _port_open(parsed.hostname or "127.0.0.1", port):
        raise RuntimeError(
            f"Windows 前置检查失败：WinAppDriver 未在 {winappdriver_url} 监听，请先启动 WinAppDriver"
        )


def _preflight_linux():
    if not os.environ.get("DISPLAY"):
        raise RuntimeError("Linux 前置检查失败：DISPLAY 未设置，无可用 X11 会话")


def preflight(platform, device=None):
    """前置条件不满足时直接抛出可读错误，不要带着残缺环境继续跑。"""
    device = device if device is not None else get_device(platform)
    if platform == "android":
        _preflight_android(device.get("capabilities") or {})
    elif platform == "ios":
        _preflight_ios()
    elif platform == "windows":
        _preflight_windows(device)
    elif platform == "linux":
        _preflight_linux()
    else:
        raise RuntimeError(f"不支持的平台 {platform}，可选 {', '.join(PLATFORMS)}")


def _build_options(platform, capabilities):
    if platform == "android":
        from appium.options.android import UiAutomator2Options

        return UiAutomator2Options().load_capabilities(capabilities)
    if platform == "ios":
        from appium.options.ios import XCUITestOptions

        return XCUITestOptions().load_capabilities(capabilities)
    if platform == "windows":
        from appium.options.windows import WindowsOptions

        return WindowsOptions().load_capabilities(capabilities)
    raise RuntimeError("Linux 无 Appium 驱动，请使用 create_airtest_device")


def create_driver(platform, serial=None):
    """创建指定设备的 Appium driver；serial 不传则用当前上下文设备（双机用例显式传两台 SN）。"""
    device = get_device(platform, serial)
    capabilities = device.get("capabilities") or {}
    preflight(platform, device)
    _assert_configured(platform, capabilities)

    from appium import webdriver

    return webdriver.Remote(
        command_executor=device.get("server_url", "http://127.0.0.1:4723"),
        options=_build_options(platform, capabilities),
    )


def create_airtest_device(platform):
    """Airtest 侧入口：图像识别兜底与 Linux 场景使用。"""
    from airtest.core.api import connect_device

    device = get_device(platform)
    uri = device.get("airtest_uri")
    if _is_placeholder(uri):
        raise RuntimeError(f"{platform} 的 airtest_uri 未配置：{uri}")
    if not uri:
        raise RuntimeError(f"config/devices.yaml 缺少 {platform}.airtest_uri")
    return connect_device(uri)
