"""Android 业务动作：设置页导航、荣耀车联协议同意与服务注销、用例基线复位。

业务知识（哪个入口、点哪些按钮）只放在这里，底层能力来自 device.py（adb 设备级）
与 ui.py（通用 UI 识别）。用例层只组合业务动作并做断言。
"""

import pathlib

from platforms.android import device, ui

REPORTS = pathlib.Path(__file__).resolve().parents[2] / "reports"

# 业务文案：同一入口在不同版本可能叫法不同，按优先级依次尝试
MORE_CONNECTIONS = ("更多连接",)
CAR_ENTRY = ("荣耀车联",)
AGREE = ("同意",)
# 首次安装是「欢迎使用」隐私弹窗，协议更新后是「变更通知」弹窗，两者都要认
AGREEMENT_TEXTS = ("欢迎使用", "变更通知", "荣耀车联用户协议", "点击“同意”")
PERMISSION_CONFIRM = ("确定", "允许")
MORE_OPTIONS = ("更多选项", "更多")
SETTINGS_ENTRY = ("设置",)
ABOUT_ENTRY = ("关于",)
STOP_SERVICE_ENTRY = ("停止荣耀车联服务",)
STOP_SERVICE_CONFIRM = ("停止服务", "同意")
ABOUT_PHONE = ("关于手机", "About phone")


# ---------- 设置页导航 ----------

def open_settings(driver):
    """打开系统设置首页。"""
    package, activity = device.app_component()
    return ui.launch(driver, package, activity)


def open_more_connections(driver):
    open_settings(driver)
    return ui.tap(driver, MORE_CONNECTIONS)


def open_honor_car_from_settings(driver):
    """业务入口：设置 -> 更多连接 -> 荣耀车联。"""
    open_more_connections(driver)
    return ui.tap(driver, CAR_ENTRY)


# ---------- 荣耀车联：首次同意与注销 ----------

def launch_honor_car(driver):
    """拉起荣耀车联应用。"""
    package, activity = device.car_app()
    return ui.launch(driver, package, activity)


def agreement_visible(driver, timeout=3):
    """是否处于用户协议弹窗：有「同意」按钮且带协议变更文案。"""
    return ui.exists(driver, AGREE, timeout=timeout) and ui.exists(driver, AGREEMENT_TEXTS, timeout=timeout)


def agree_honor_car_service(driver):
    """首次同意：协议弹窗点「同意」，随后系统权限弹窗点「确定」。返回点过的按钮。"""
    clicked = [ui.tap(driver, AGREE, timeout=10)]
    if ui.exists(driver, PERMISSION_CONFIRM, timeout=5):
        clicked.append(ui.tap(driver, PERMISSION_CONFIRM, timeout=5))
    return clicked


def agree_if_needed(driver):
    """已同意过则跳过，未同意则走首次同意流程。"""
    if not agreement_visible(driver):
        return []
    return agree_honor_car_service(driver)


def revoke_honor_car_service(driver):
    """注销：拉起荣耀车联 -> 右上角三个点 -> 设置 -> 关于 -> 停止荣耀车联服务 -> 确认。"""
    launch_honor_car(driver)
    if agreement_visible(driver, timeout=10):
        agree_honor_car_service(driver)
        # 首次同意后向导会退出应用，需要重新拉起才能进主页面
        launch_honor_car(driver)
    ui.tap(driver, MORE_OPTIONS, desc=True, timeout=15)
    ui.tap(driver, SETTINGS_ENTRY, timeout=5)
    ui.tap(driver, ABOUT_ENTRY, timeout=5)
    ui.tap(driver, STOP_SERVICE_ENTRY, max_swipes=2, timeout=5)
    return ui.tap(driver, STOP_SERVICE_CONFIRM, timeout=5)


# ---------- 功能 1 级：设置页关于手机 ----------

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
