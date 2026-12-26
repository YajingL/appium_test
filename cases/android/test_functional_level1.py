"""Android 功能 1 级：蓝牙扫描列表、WLAN 连接与重连、设置页关于手机、荣耀车联同意/注销。"""

import pytest

from platforms.android import business, device, honor_business
from utils.driver_factory import get_device

pytestmark = [pytest.mark.android, pytest.mark.functional, pytest.mark.level1]


def test_android_bluetooth_scan_list():
    """打开蓝牙后能读出配对/扫描到的设备列表。"""
    original = device.get_bluetooth()
    try:
        assert device.set_bluetooth(True) is True, "蓝牙未能打开"
        devices = device.bluetooth_bonded_devices()
        assert isinstance(devices, list), f"蓝牙设备列表格式异常：{devices!r}"
        if not devices:
            pytest.skip("当前设备没有已配对蓝牙设备，无法校验扫描结果内容")
        assert all(len(address) == 17 for address in devices), f"设备地址格式异常：{devices}"
    finally:
        device.set_bluetooth(original)


def test_android_wlan_connected_ssid():
    """按配置的 WLAN 连接后，读到的已连接名称应与系统状态一致，且能扫描到网络。"""
    network = device.wifi_network()
    try:
        status = business.connect_configured_wifi(network["ssid"])
        assert status["ssid"] == network["ssid"], f"连接的 WLAN 名称不对：{status}"
        assert status["connected"] == status["ssid"], f"连接状态与 WifiInfo 不一致：{status}"
        assert device.wifi_scan_ssids(), "未扫描到任何 WLAN"
    finally:
        device.set_wlan(False)


def test_android_wlan_reconnect():
    """清掉连接数据后重新连接配置网络，应能再次连回同一 SSID。"""
    network = device.wifi_network()
    try:
        business.connect_configured_wifi(network["ssid"])
        device.set_wlan(False)
        device.wifi_forget([network["ssid"]])
        assert business.connect_configured_wifi(network["ssid"])["ssid"] == network["ssid"], "重连后名称不一致"
    finally:
        device.set_wlan(False)


def test_android_settings_about_phone(driver):
    """设置页下拉找到「关于手机」并进入，截图留证。"""
    shot = business.about_phone(driver)
    assert shot.exists() and shot.stat().st_size > 0, f"截图未落盘：{shot}"
    assert driver.current_package == get_device("android")["capabilities"].get("appium:appPackage"), (
        "点击后前台应用异常"
    )


def test_android_honor_car_first_agree(driver):
    """首次同意荣耀车辆服务：设置 -> 更多连接 -> 荣耀车联 -> 同意 -> 确定。"""
    honor_business.open_honor_car_from_settings(driver)
    assert honor_business.agreement_visible(driver, timeout=10), "首次进入荣耀车联未出现用户协议弹窗"

    clicked = honor_business.agree_honor_car_service(driver)
    assert "同意" in clicked, f"未点到「同意」按钮：{clicked}"
    assert not honor_business.agreement_visible(driver), "点击同意后协议弹窗仍在"


def test_android_honor_car_revoke_service(driver):
    """注销荣耀车联服务：右上角三个点 -> 设置 -> 关于 -> 停止荣耀车联服务 -> 确认。"""
    button = honor_business.revoke_honor_car_service(driver)
    assert button in honor_business.STOP_SERVICE_CONFIRM, f"注销确认按钮异常：{button}"

    honor_business.launch_honor_car(driver)
    assert honor_business.agreement_visible(driver, timeout=10), "注销后荣耀车联服务未停止（重新进入未要求同意）"


def test_android_honor_car_requires_agree_again_after_revoke(driver):
    """同意服务后注销，再次进入荣耀车联仍应弹出协议要求重新同意。"""
    honor_business.launch_honor_car(driver)
    if honor_business.agreement_visible(driver, timeout=10):
        honor_business.agree_honor_car_service(driver)
    assert not honor_business.agreement_visible(driver), "同意后仍显示协议弹窗"

    honor_business.revoke_honor_car_service(driver)
    honor_business.launch_honor_car(driver)
    assert honor_business.agreement_visible(driver, timeout=10), "注销后再次进入未要求重新同意"
