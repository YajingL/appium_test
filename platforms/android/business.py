"""Android 业务公共层：厂商路由、通用设置导航、按配置连 WLAN、用例基线复位。

厂商专属业务（荣耀分享、荣耀车联、一加分享等）放在 platforms/android/<vendor>_business.py，
由 for_vendor() 路由；设备级 device.py 与通用 UI 级 ui.py 各厂商共用。
"""

import importlib
import pathlib

from platforms.android import device, ui

REPORTS = pathlib.Path(__file__).resolve().parents[2] / "reports"


def for_vendor(vendor=None):
    """按厂商路由业务模块：honor -> honor_business.py，oppo -> oppo_business.py。

    开关文案、文件路径、应用界面操作等厂商差异只落在 platforms/android/<vendor>_business.py。
    vendor 不传时取当前上下文设备。
    """
    if vendor is None:
        from utils.driver_factory import current_serial, vendor_of

        vendor = vendor_of("android", current_serial("android"))
    if not vendor:
        raise RuntimeError("config/devices.yaml 的 android.devices 未配置 vendor，无法选择厂商 business")
    try:
        return importlib.import_module(f"platforms.android.{vendor}_business")
    except ModuleNotFoundError as exc:
        raise RuntimeError(f"缺少厂商业务模块 platforms/android/{vendor}_business.py") from exc


ABOUT_PHONE = ("关于手机", "About phone")


# ---------- 通用设置导航 ----------

def open_settings(driver):
    """打开系统设置首页。"""
    package, activity = device.app_component()
    return ui.launch(driver, package, activity)


def about_phone(driver):
    """设置 -> 关于手机，返回截图路径。"""
    open_settings(driver)
    ui.tap(driver, ABOUT_PHONE, max_swipes=6)
    return ui.screenshot(driver, REPORTS / "android" / "about_phone.png")


# ---------- 功能 1 级：按配置连接 WLAN ----------

def connect_configured_wifi(ssid=None):
    """按 wifiNetworks 配置连接网络，返回连接后的状态。"""
    network = device.wifi_network(ssid)
    if not device.wifi_connect(network["ssid"], network.get("password"), network.get("security", "wpa2")):
        raise AssertionError(f"WLAN 未能连接到 {network['ssid']}")
    return device.wifi_status()


# ---------- 基线：用例前后统一复位 ----------

def reset_baseline():
    """回到统一基线：桌面、清业务应用数据、关蓝牙并清配对、关 WLAN 并清测试网络。

    用例执行前与结束后各调用一次，保证每条用例都从同一状态开始、结束后不留脏数据。
    """
    device.screen_on()
    device.press_home()
    result = {"apps": ui.clear_business_data()}

    if device.get_bluetooth():
        device.set_bluetooth(False)
    result["bluetooth_bonds"] = device.bluetooth_forget_all()

    if device.get_wlan():
        device.set_wlan(False)
    result["wifi_forgotten"] = device.wifi_forget()
    return result
